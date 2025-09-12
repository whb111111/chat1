import React from "react"
import { useEffect, useState, useRef } from "react"
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';
import { Pointer, BotMessageSquare, Plus, ChevronDown, ChevronUp, CircleCheck, CircleX } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { v4 as uuidv4 } from 'uuid';
import { EndTimeFilter } from '@/components/EndTimeFilter';

import { Label } from "@/components/ui/label"
import { Loading } from '@/components/Loading';
import { BudgetIcon } from '@/components/icons';
import { ChatIntegrationNative } from '@/components/AddressSelector';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"

import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuTrigger,
    DropdownMenuSeparator,
    DropdownMenuGroup,
} from "@/components/ui/dropdown-menu"
import { useChatInteract } from "@chainlit/react-client"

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

export default function SelectAddress() {
    const { token, wallet_address } = props;
    console.log(props, 'propsss');
    const [selectAddress, setselectAddress] = useState()
    const [currentView, setCurrentView] = useState('main');

    const [selectModel, setselectModel] = useState('Manual')
    const [budgetisFinished, setbudgetisFinished] = useState(false)
    const [isShowAddress, setisShowAddress] = useState(false)
    const [addressSelectFinished, setaddressSelectFinished] = useState(false)
    const [isClickConfirm, setisClickConfirm] = useState(false)

  


    useEffect(() => {
        console.log(selectAddress, 'selectAddressselectAddressselectAddress');
        return () => {
        }
    }, [selectAddress])

    //budget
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
    const [isConfirmClicked, setIsConfirmClicked] = useState(false) // 新增：跟踪确认按钮是否已点击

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

        const PayMethod = localStorage.getItem('PayMethod')
        if (PayMethod !== 'usdc') {
            setorderStatus('start')
            const payloadToSend = {}
            payloadToSend["PayMethod"] = PayMethod
            callAction({
                name: 'budget_signed',
                payload: payloadToSend
            });
            return;
        }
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
            // 解析签名
            const r = signatureStr.slice(0, 66);
            const s = '0x' + signatureStr.slice(66, 130);
            const v = parseInt(signatureStr.slice(130, 132), 16);
            // Notify backend (Chainlit callAction) signature completed
            try {
                const payloadToSend = { signature: signatureStr, owner, spender, value, nonce, deadline, token: usdcAddress, chainId, r, s, v }; // Added r, s, v
                payloadToSend["PayMethod"] = localStorage.getItem('PayMethod') || 'usdc'
                // Removed console.log for payloadToSend, as per user's request for cleaner output after diagnosis
                console.log('Sending budget_signed action with payload:', payloadToSend);
                callAction({
                    name: 'budget_signed',
                    payload: payloadToSend
                });
            } catch (err) {
                setError('Failed to send budget_signed action');
                console.warn('callAction failed:', err);
            }
        } catch (e) {
            setError(e.message || 'Signature failed');
        } finally {
            setSigning(false);
        }
    }
    // 新增：Set Budget 下拉专用状态
    const [budgetDropdownOpen, setBudgetDropdownOpen] = useState(false);
    const [budgetDropdownValue, setBudgetDropdownValue] = useState('alipay');
    const [budgetDropdownLabel, setBudgetDropdownLabel] = useState('alipay');
    // ...existing code...
    // 组件挂载时设置默认值
    useEffect(() => {
        // 设置默认支付方式为usdc
        setBudgetDropdownValue('alipay');
        setBudgetDropdownLabel('alipay');
        localStorage.setItem('PayMethod', 'alipay');
    }, []);
    
    const handlePayMethodSelect = (value, label) => {
        localStorage.setItem('PayMethod', value)
    }

    const handleConfirm = () => {
        executePermitSignature()
        const addrId = selectAddress?.addrId
        callAction({
            name: "SelectAddress",
            payload: {
                addrId: selectAddress?.addrId,
                consignee: selectAddress?.consignee,
                addr: selectAddress?.addr,
                mobile: selectAddress?.mobile
            }
      
        });
        const combined_message = `Confirmation about shopping amount is ${budget} and about the recipient address id is ${addrId} `
        console.log(combined_message)
        const message = {
        threadId: '',
        id: uuidv4(),
        name: 'User',
        type: 'user_message',
        output: combined_message,
        createdAt: new Date().toISOString(),
        metadata: { location: window.location.href }
        };
        sendMessage(message, [])    
        setIsConfirmClicked(true) // 设置确认按钮已点击
        setaddressSelectFinished(true)
    }

    return (
        <div className="autoModelContainer">
            {/* 选择地址组件 */}
            <ChatIntegrationNative Token={token} WalletAddress={wallet_address} setselectAddress={setselectAddress} currentView={currentView} setCurrentView={setCurrentView} ></ChatIntegrationNative>
            {/* 支付方式组件 */}
            {
                currentView === 'main' && <>

                    <div className="flex budgetTit font-[InterMedium] mb-[16px] pt-[20px] font-[16px] items-center" >
                    
                    <BudgetIcon className='w-[15px] mr-[5px]'></BudgetIcon>
                    Confirm the budget, then transfer me the money</div>
                    <div className="flex  w-full budgetContainer">
                        {/* 移动：Pay Method 组件放在最前面 */}
                        <div className="w-[245px] flex-[1]">
                            <span>Pay Method</span>
                            <DropdownMenu open={budgetDropdownOpen} onOpenChange={setBudgetDropdownOpen}>
                                <DropdownMenuTrigger asChild disabled={isConfirmClicked} className='w-[245px]' >
                                    <Button variant="outline" className='justify-start  pl-[10px] py-1 h-[40px] min-h-[40px]' >
                                        <img src={budgetDropdownLabel === 'alipay' ? 'public/images/alipay-logo.png' : 'public/images/usdc-logo.png'} alt="" className="w-[18px] h-[18px] mr-[4px]" />
                                        {budgetDropdownLabel || "alipay"}
                                        {budgetDropdownOpen ? (
                                            <ChevronUp className="h-4 w-4 text-gray-500" />
                                        ) : (
                                            <ChevronDown className="h-4 w-4 text-gray-500" />
                                        )}
                                    </Button>
                                </DropdownMenuTrigger>
                                <DropdownMenuContent className='w-[245px]'>
                                    <DropdownMenuGroup className='dropMenuGrop '>
                                        {[
                                            { label: "alipay", value: "alipay",imgUrl:'public/images/alipay-logo.png' },
                                            { label: "usdc", value: "usdc",imgUrl:'public/images/usdc-logo.png' },

                                        ].map((option) => {
                                            const isSelected = budgetDropdownValue === option.value ||
                                                (budgetDropdownValue === '' && option.value === 'alipay');
                                            return (
                                                <DropdownMenuItem
                                                    key={option.value}
                                                    onSelect={() => {
                                                        handlePayMethodSelect(option.value, option.label);
                                                        setBudgetDropdownValue(option.value);
                                                        setBudgetDropdownLabel(option.label);
                                                        setBudgetDropdownOpen(false);
                                                    }}
                                                    className={`DropItemMenu mb-[4px] ${isSelected ? "activeItem bg-blue-100" : ""}`}
                                                >
                                                     <img src={option.imgUrl} alt="" className="w-[18px] h-[18px] mr-[4px]" />
                                                    {option.label}
                                                    {isSelected && <span className="ml-2 text-blue-600">✓</span>}
                                                </DropdownMenuItem>
                                            );
                                        })}
                                    </DropdownMenuGroup>
                                </DropdownMenuContent>
                            </DropdownMenu>
                        </div>
                        <div className="w-[245px] flex-[1]">
                            <span>Set Budget</span>
                            <Input
                                type="number"
                                value={budget}
                                onChange={e => setBudget(e.target.value)}
                                className="w-[375px] h-[40px]"
                                placeholder="Please neter amount"
                                disabled={isConfirmClicked}
                            />
                        </div>
                        <div className="w-[245px] flex-[1]">
                            <span>Set Deadline</span>
                            <EndTimeFilter endDate={deadlineAt}
                                onEndDateChange={setDeadlineAt} displayMode="full" className="h-[40px]" disabled={isConfirmClicked}></EndTimeFilter>
                            {expiresAt ? (
                                <div className="w-full ExpiresInfo">
                                    <span className="text-xs text-gray-500">Expires at: {expiresAt}</span>
                                </div>
                            ) : <div className="ExpiresInfo"> </div>
                            }

                        </div>
                    </div>
                    {
                        !isConfirmClicked && <Button
                            onClick={handleConfirm}
                            disabled={isConfirmClicked || signing || !budget || !deadlineAt}
                            className='buyButton w-[100px] h-[40px] ml-auto'
                        >
                            Confirm
                        </Button>
                    }

                </>
            }

        </div>
    );
}
