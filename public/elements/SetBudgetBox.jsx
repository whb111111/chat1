import React, { useEffect, useRef } from "react"

import { useState } from "react";
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { useChatInteract } from "@chainlit/react-client"
import { v4 as uuidv4 } from 'uuid';
import { EndTimeFilter } from '@/components/EndTimeFilter';
// EIP-2612 Permit 域和类型
const getDomain = (contractAddress, chainId, tokenName, tokenVersion) => ({
  name: tokenName,
  version: tokenVersion,
  chainId: chainId,
  verifyingContract: contractAddress,
});
const getTypes = () => ({
  Permit: [
    { name: 'owner', type: 'address' },
    { name: 'spender', type: 'address' },
    { name: 'value', type: 'uint256' },
    { name: 'nonce', type: 'uint256' },
    { name: 'deadline', type: 'uint256' },
  ],
});

// Sepolia network parameters
const SEPOLIA_CHAIN_ID_HEX = "0xaa36a7";
const SEPOLIA_PARAMS = {
  chainId: SEPOLIA_CHAIN_ID_HEX,
  chainName: "Sepolia",
  nativeCurrency: { name: "SepoliaETH", symbol: "ETH", decimals: 18 },
  rpcUrls: ["https://sepolia.infura.io/v3/9511773c563f4094b07478fb1706488b"],
  blockExplorerUrls: ["https://sepolia.etherscan.io"]
};

async function switchToSepolia(ethereum) {
  try {
    await ethereum.request({
      method: "wallet_switchEthereumChain",
      params: [{ chainId: SEPOLIA_CHAIN_ID_HEX }]
    });
    return true;
  } catch (switchError) {
    if (switchError.code === 4902) {
      try {
        await ethereum.request({
          method: "wallet_addEthereumChain",
          params: [SEPOLIA_PARAMS]
        });
        return true;
      } catch (addError) {
        throw new Error("Failed to add Sepolia network");
      }
    }
    throw new Error("Failed to switch to Sepolia network");
  }
}
const LoadingSpinner = ({ size = "w-4 h-4" }) => (
  <div className={`animate-spin rounded-full border-2 border-black-300 border-t-blue-600 ${size}`}></div>
);
export default function SetBudgetBox() {
  const [budget, setBudget] = useState("");
  // Use a datetime-local input for absolute expiry time
  const [deadlineAt, setDeadlineAt] = useState("");
  const [signing, setSigning] = useState(false);
  const [signature, setSignature] = useState(null);
  const [error, setError] = useState(null);
  const { sendMessage } = useChatInteract();
  const [waletAddress, setwaletAddress] = useState('')
  const [orderStatus, setorderStatus] = useState('')
  const pollTimerRef = useRef(null)

  // Your parameters
  const usdcAddress = "0x1c7D4B196Cb0C7B01d743Fbc6116a902379C7238"; // Sepolia USDC
  const usdcName = "USDC"; // Hardcoded as per user's request
  const usdcVersion = "2"; // Hardcoded as per user's request
  const chainId = 11155111; // Sepolia
  const spender = "0xd29427Eee41C6cB3BCb58F84820c62E8A9ab324b"; // Backend wallet address

  let expiresAt = "";
  if (deadlineAt) {
    const dt = new Date(deadlineAt);
    if (!isNaN(dt.getTime())) {
      expiresAt = dt.toLocaleString("en-US", {
        year: "numeric", month: "short", day: "numeric",
        hour: "2-digit", minute: "2-digit", second: "2-digit",
        hour12: true,
      });
    }
  }

  async function executePermitSignature() {
    setError(null);
    setSigning(true);
    setSignature(null);
    try {
      if (!window.ethereum) throw new Error("MetaMask not connected");
      // 1. Automatically switch to sepolia
      await switchToSepolia(window.ethereum);
      // 2. Get current account
      const accounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
      const owner = accounts[0];
      setwaletAddress(owner);

      // 1. Check Sepolia ETH balance (for gas)
      const ethBalanceHex = await window.ethereum.request({
        method: 'eth_getBalance',
        params: [owner, 'latest']
      });
      const ethBalance = parseInt(ethBalanceHex, 16);
      if (ethBalance <= 0) {
        setError('Insufficient Sepolia ETH for gas. Please get testnet ETH first.');
        setSigning(false);
        return;
      }

      // 2. Check USDC balance
      const balanceData = await window.ethereum.request({
        method: 'eth_call',
        params: [{
          to: usdcAddress,
          data: '0x70a08231' + owner.slice(2).padStart(64, '0')
        }, 'latest']
      });
      const usdcBalance = parseInt(balanceData, 16); // USDC contract returns balance in smallest unit (6 decimals)
      const value = Math.floor(Number(budget) * 1e6); // User input amount, also in smallest unit
      if (usdcBalance < value) {
        setError(`Insufficient USDC balance. Current: ${(usdcBalance / 1e6).toFixed(2)}, Required: ${(value / 1e6).toFixed(2)}`);
        setSigning(false);
        return;
      }

      // --- START: Dynamic Nonce Fetching ---
      // Get current nonce from USDC contract
      const nonceData = await window.ethereum.request({
        method: 'eth_call',
        params: [{
          to: usdcAddress, // Use usdcAddress here
          data: '0x7ecebe00' + owner.slice(2).padStart(64, '0') // nonces(address) function selector
        }, 'latest']
      });
      const nonce = parseInt(nonceData, 16);
      console.log('Fetched Nonce:', nonce); // Log fetched nonce
      // --- END: Dynamic Nonce Fetching ---

      // 3. Assemble EIP-712 data
      if (!deadlineAt) throw new Error("Please select a deadline");
      const selectedDate = new Date(deadlineAt);
      if (isNaN(selectedDate.getTime())) throw new Error("Invalid deadline");
      const deadline = Math.floor(selectedDate.getTime() / 1000); // Selected absolute expiry time (seconds)
      const domain = getDomain(usdcAddress, chainId, usdcName, usdcVersion); // Use hardcoded usdcName, usdcVersion
      // Added logging for domain parameters
      console.log('EIP-712 Domain Parameters:', {
        name: domain.name,
        version: domain.version,
        chainId: domain.chainId,
        verifyingContract: domain.verifyingContract,
      });
      const types = getTypes();
      const message = { owner, spender, value, nonce, deadline };
      // 4. Generate signature
      const signatureStr = await window.ethereum.request({
        method: 'eth_signTypedData_v4',
        params: [owner, JSON.stringify({
          types: {
            ...types, EIP712Domain: [
              { name: 'name', type: 'string' },
              { name: 'version', type: 'string' },
              { name: 'chainId', type: 'uint256' },
              { name: 'verifyingContract', type: 'address' },
            ]
          },
          primaryType: 'Permit',
          domain,
          message,
        })],
      });
      setSignature(signatureStr);
      console.log('EIP-2612 Permit Signature:', signatureStr);
      //Update status
      updateOrderStatus(accounts[0])
      setorderStatus('start')
      // 解析签名
      const r = signatureStr.slice(0, 66);
      const s = '0x' + signatureStr.slice(66, 130);
      const v = parseInt(signatureStr.slice(130, 132), 16);

      // Notify backend (Chainlit callAction) signature completed
      try {
        const payloadToSend = { signature: signatureStr, owner, spender, value, nonce, deadline, token: usdcAddress, chainId, r, s, v }; // Added r, s, v
        // Removed console.log for payloadToSend, as per user's request for cleaner output after diagnosis
        console.log('Sending budget_signed action with payload:', payloadToSend);
        callAction({
          name: 'budget_signed',
          payload: payloadToSend
        });
        // const message = {
        //   threadId: '',
        //   id: uuidv4(),
        //   name: 'User',
        //   type: 'user_message',
        //   output: `the amount is ${value} CNY`,
        //   createdAt: new Date().toISOString(),
        //   metadata: { location: window.location.href }
        // };
        // sendMessage(message, [])
      } catch (err) {
        console.warn('callAction failed:', err);
      }
    } catch (e) {
      setError(e.message || 'Signature failed');
    } finally {
      setSigning(false);
    }
  }

  //Set order status
  const updateOrderStatus = async (AccountAddress) => {
    try {
      const response = await fetch(`/front/set_status `, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(
          {
            wallet_address: AccountAddress,
            status: 'start'
          }
        )
      })
      if (response.ok && response.status === 200) {
        const result = await response.json();
        console.log('====================================');
        console.log(result, 'result');
        console.log('====================================');
      } else {
        throw new Error('Network response was not ok');
      }
    } catch (error) {
      throw new Error('Network response was not ok');
    }
  }
  //Poll order status
  const pollOrderStatus = async () => {
    try {
      if (!waletAddress) return;
      const response = await fetch(`/front/get_status?wallet_address=${waletAddress} `, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      })
      if (response.ok && response.status === 200) {
        const result = await response.json();
        const st = result && result.status
        setorderStatus(st)
        return st
      } else {
        throw new Error('Network response was not ok');
      }
    } catch (error) {
      throw new Error('Network response was not ok');
    }
  }


  const startPollingOrderStatus = () => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    pollTimerRef.current = setInterval(async () => {
      try {
        const st = await pollOrderStatus();
        if (st === 'finish' || st === 'paid' || st === 'done') {
          clearInterval(pollTimerRef.current);
          pollTimerRef.current = null;
          updateOrderStatus(waletAddress)
        }
      } catch (e) {
        console.warn('pollOrderStatus error:', e);
      }
    }, 5000);
  }
  useEffect(() => {
    return () => {
      if (pollTimerRef.current) {
        clearInterval(pollTimerRef.current);
        pollTimerRef.current = null;
      }
    }
  }, [])
  useEffect(() => {
    if (!waletAddress || !signature) return;
    startPollingOrderStatus()
    return () => {

    }
  }, [waletAddress, signature])



  return (
    <div className="SetBudgetBox w-full">
      <div className="flex  w-full budgetContainer">
        <div className="w-[375px] flex-[1]">
          <span>Set Budget</span>
          <Input
            type="number"
            value={budget}
            onChange={e => setBudget(e.target.value)}
            className="w-[375px] h-[40px]"
            placeholder="Please neter amount"
          />
        </div>
        <div className="w-[375px] flex-[1]">
          <span>Set Deadline</span>
          <EndTimeFilter endDate={deadlineAt}
            onEndDateChange={setDeadlineAt} displayMode="full"></EndTimeFilter>
          {expiresAt ? (
            <div className="w-full ExpiresInfo">
              <span className="text-xs text-gray-500">Expires at: {expiresAt}</span>
            </div>
          ) : <div className="ExpiresInfo"> </div>
          }

        </div>
      </div>


      {
        orderStatus === 'start' ?
          <div className="buttonDom">
            <Button className="ml-auto" disabled >  
              {/* <LoadingSpinner size="w-4 h-4" /> */}
               Pending...</Button>
          </div>

          : orderStatus === 'finish' ? <>

          </> : (
            <div className="buttonDom">
              <Button onClick={executePermitSignature} disabled={signing || !budget || !deadlineAt} className="ml-auto">
                {signing ? 'Signing...' : 'Confirm'}
              </Button>
            </div>

          )
      }
      {signature && (
        <div className="w-full signInfo">
          <span className="break-all">
            Signature: {signature.length > 8 ? `${signature.slice(0, 4)}...${signature.slice(-4)}` : signature}
          </span>
        </div>
      )}
      {error && (
        <div className="w-full errorText">
          <span className="text-red-600 text-xs">{error}</span>
        </div>
      )}
    </div>
  );
}