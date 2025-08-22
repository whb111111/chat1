import { useState } from "react";
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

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

// Sepolia网络参数
const SEPOLIA_CHAIN_ID = 11155111;
const SEPOLIA_CHAIN_ID_HEX = "0xaa36a7";
const SEPOLIA_PARAMS = {
  chainId: SEPOLIA_CHAIN_ID_HEX,
  chainName: "Sepolia",
  nativeCurrency: { name: "SepoliaETH", symbol: "ETH", decimals: 18 },
  rpcUrls: ["https://rpc.sepolia.org"],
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

export default function SetBudgetBox() {
  const [budget, setBudget] = useState("");
  const [deadlineSec, setDeadlineSec] = useState("");
  const [signing, setSigning] = useState(false);
  const [signature, setSignature] = useState(null);
  const [error, setError] = useState(null);

  // 你自己的参数
  const usdcAddress = "0x1c7D4B196Cb0C7B01d743Fbc6116a902379C7238"; // Sepolia USDC
  const usdcName = "USD Coin";
  const usdcVersion = "1";
  const chainId = SEPOLIA_CHAIN_ID; // Sepolia
  const spender = "0xB894712a18cE4ab381E0D6EbdB9411D092dE25E4"; // 后端钱包地址
  const nonce = 0; // 默认0

  let expiresAt = "";
  if (deadlineSec && !isNaN(Number(deadlineSec))) {
    const ts = Math.floor(Date.now() / 1000) + Number(deadlineSec);
    expiresAt = new Date(ts * 1000).toLocaleString("en-US", {
      year: "numeric", month: "short", day: "numeric",
      hour: "2-digit", minute: "2-digit", second: "2-digit",
      hour12: true,
    });
  }

  async function executePermitSignature() {
    setError(null);
    setSigning(true);
    setSignature(null);
    try {
      if (!window.ethereum) throw new Error("MetaMask not connected");
      // 1. 自动切换到sepolia
      await switchToSepolia(window.ethereum);
      // 2. 获取当前账户
      const accounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
      const owner = accounts[0];
      // 3. 组装 EIP-712 数据
      const value = Math.floor(Number(budget) * 1e6); // USDC 6位小数
      const deadline = Math.floor(Date.now() / 1000) + Number(deadlineSec); // 用户输入秒数
      const domain = getDomain(usdcAddress, chainId, usdcName, usdcVersion);
      const types = getTypes();
      const message = { owner, spender, value, nonce, deadline };
      // 4. 生成签名
      const signatureStr = await window.ethereum.request({
        method: 'eth_signTypedData_v4',
        params: [owner, JSON.stringify({
          types: { ...types, EIP712Domain: [
            { name: 'name', type: 'string' },
            { name: 'version', type: 'string' },
            { name: 'chainId', type: 'uint256' },
            { name: 'verifyingContract', type: 'address' },
          ] },
          primaryType: 'Permit',
          domain,
          message,
        })],
      });
      setSignature(signatureStr);
      console.log('EIP-2612 Permit Signature:', signatureStr);
      // 通知后端（Chainlit callAction）签名已完成
      try {
        callAction({
          name: 'budget_signed',
          payload: { signature: signatureStr, owner, spender, value, nonce, deadline, token: usdcAddress, chainId }
        });
      } catch (err) {
        console.warn('callAction failed:', err);
      }
    } catch (e) {
      setError(e.message || 'Signature failed');
    } finally {
      setSigning(false);
    }
  }

  return (
    <div className="flex flex-col items-start space-y-2 w-full">
      <div className="flex items-center space-x-2 w-full">
        <span>Set Budget (USDT)</span>
        <Input
          type="number"
          value={budget}
          onChange={e => setBudget(e.target.value)}
          className="w-32"
          placeholder="Enter amount"
        />
      </div>
      <div className="flex items-center space-x-2 w-full">
        <span>Set Deadline</span>
        <Input
          type="number"
          value={deadlineSec}
          onChange={e => setDeadlineSec(e.target.value)}
          className="w-32"
          placeholder="Enter deadline (s)"
        />
        <Button onClick={executePermitSignature} disabled={signing || !budget || !deadlineSec}>
          {signing ? 'Signing...' : 'Confirm'}
        </Button>
      </div>
      {expiresAt && (
        <div className="w-full">
          <span className="text-xs text-gray-500">Expires at: {expiresAt}</span>
        </div>
      )}
      {signature && (
        <div className="w-full mt-2">
          <span className="text-green-600 text-xs font-mono break-all">Signature: {signature}</span>
        </div>
      )}
      {error && (
        <div className="w-full mt-2">
          <span className="text-red-600 text-xs">{error}</span>
        </div>
      )}
    </div>
  );
}