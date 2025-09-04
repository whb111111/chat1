import React from "react"
import { useEffect, useState, useRef } from "react"
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';
import { Pointer, BotMessageSquare, Plus, ChevronDown, ChevronUp, CircleCheck,CircleX } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { v4 as uuidv4 } from 'uuid';
import { EndTimeFilter } from '@/components/EndTimeFilter';

import { Label } from "@/components/ui/label"
import { Loading } from '@/components/Loading';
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
    const [selectModel, setselectModel] = useState('Manual')
    const [budgetisFinished, setbudgetisFinished] = useState(false)
    const [isShowAddress, setisShowAddress] = useState(false)
    const [addressSelectFinished, setaddressSelectFinished] = useState(false)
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
         setbudgetisFinished(true)
         setisShowAddress(true)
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

    //////////////////////////////////////////
    const { Token, wallet_address } = props;
    const BASE_MALL_URL = "https://avatar.sr007.com"

    const [isShowLoading, setisShowLoading] = useState(true)

    const [addresses, setAddresses] = useState([])
    const [options, setOptions] = useState([]);

    const [selectedValue, setSelectedValue] = useState("")
    const [selectedLabel, setSelectedLabel] = useState("")
    const [isAddNew, setIsAddNew] = useState(false)
    const [isConfirm, setIsConfirm] = useState(false)
    const [isOpen, setIsOpen] = useState(false)

    // Form fields
    const [txtName, setTxtName] = useState("")
    const [txtMobile, setTxtMobile] = useState("")
    const [txtAddress, setTxtAddress] = useState("")
    const [errors, setErrors] = useState({})
    const selectedAddressDetails = addresses.find((addr) => addr.addrId === selectedValue)
    const [isConfirmClicked, setIsConfirmClicked] = useState(false) // 新增：跟踪确认按钮是否已点击
    // 获取地址信息
    const getAddressList = async () => {
        try {
            const response = await fetch(`${BASE_MALL_URL}/mall4cloud_user/ua/user/useraddrlist`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    "Authorization": Token ? Token : localStorage.getItem('TOKEN')
                },
                body: JSON.stringify(
                    {
                        walletAddress: wallet_address
                    }
                )
            })
            if (response.ok && response.status === 200) {
                setisShowLoading(false)
                const result = await response.json();
                const { data } = result
                if (data && data.length !== 0) {
                    setAddresses(data);
                    setOptions(data.map(addr => ({
                        label: `${addr.addr}`,
                        value: addr.addrId
                    })));
                    if (selectedLabel && selectedValue) {

                    } else {
                        setSelectedValue(data[0].addrId);
                        setSelectedLabel(data[0].addr);
                    }

                } else {
                    setAddresses([]);
                }

            } else {
                throw new Error('Network response was not ok');
            }
        } catch (error) {
            throw new Error('Network response was not ok');
        }
    }
    // 增加地址信息
    const addUserAddress = async () => {
        try {
            const Params = {
                walletAddress: wallet_address,
                consignee: txtName.trim(),
                addr: txtAddress.trim(),
                mobile: txtMobile.trim()
            }
            const response = await fetch(`${BASE_MALL_URL}/mall4cloud_user/user_addr/createUserAddress`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    "Authorization": localStorage.getItem('TOKEN')
                },
                body: JSON.stringify(
                    Params
                )
            })
            if (response.ok && response.status === 200) {
                const result = await response.json();
                console.log(result, 'add成功');
                const { data } = result
                // 重新获取地址列表
                await getAddressList();

                setSelectedValue(data.addrId);
                setSelectedLabel(data.addr);


            } else {
                throw new Error('Network response was not ok');
            }
        } catch (error) {
            throw new Error('Network response was not ok');
        }
    }

    const truncateNumber = (number) => {
        if (number.length <= 8) return number
        return number.substring(0, 3) + "***" + number.substring(number.length - 4)
    }

    const handleSelect = (value, label) => {
        setSelectedValue(value)
        setSelectedLabel(label)
        setIsOpen(false)
        setIsConfirmClicked(false) // 切换地址时重置确认按钮状态
        setTxtName('');
        setTxtAddress('');
        setTxtMobile('');
        setErrors({});
    }

    const handleAddNew = () => {
        setIsAddNew(true)
        setIsOpen(false)
    }

    const handleName = (e) => {
        setTxtName(e.target.value)
        if (errors.name) {
            setErrors((prev) => ({ ...prev, name: undefined }))
        }
    }

    const handleMobile = (e) => {
        setTxtMobile(e.target.value)
        if (errors.mobile) {
            setErrors((prev) => ({ ...prev, mobile: undefined }))
        }
    }

    const handleAddress = (e) => {
        setTxtAddress(e.target.value)
        if (errors.address) {
            setErrors((prev) => ({ ...prev, address: undefined }))
        }
    }

    const handleSave = () => {
        const newErrors = {}

        if (!txtName.trim()) {
            newErrors.name = "Name is required"
        }
        if (!txtMobile.trim()) {
            newErrors.mobile = "Mobile phone is required"
        }
        if (!txtAddress.trim()) {
            newErrors.address = "Address is required"
        }

        if (Object.keys(newErrors).length > 0) {
            setErrors(newErrors)
            return
        }
        addUserAddress()
        // Reset form
        setTxtName("")
        setTxtMobile("")
        setTxtAddress("")
        setErrors({})
        setIsAddNew(false)

    }
    const handleCancleSave = () => {
        // Reset form
        setTxtName("")
        setTxtMobile("")
        setTxtAddress("")
        setErrors({})
        setIsAddNew(false)
    }
    useEffect(() => {
        getAddressList()
        return () => {
        }
    }, [isOpen])

    const handleConfirm = () => {
        const username = selectedAddressDetails.consignee
        const address = selectedAddressDetails.addr
        const mobile = selectedAddressDetails.mobile
        const addrid = selectedAddressDetails.addrId

        address_info = `the address is: ${username}-${address}-${mobile}`
        const message = {
            threadId: '',
            id: uuidv4(),
            name: 'User',
            type: 'user_message',
            output: address_info,
            createdAt: new Date().toISOString(),
            metadata: { location: window.location.href }
        };

        callAction({
            name: "SelectAddress",
            payload: {
                addrid: addrid,
                username: username,
                address: address,
                mobile: mobile
            }
        });
        setIsConfirmClicked(true) // 设置确认按钮已点击
        setaddressSelectFinished(true)
    }

    return (
        <div className="autoModelContainer">
            <div className="selectModel flex ">
                <div className="methodTit" >Shopping Method</div>
                <RadioGroup defaultValue={selectModel} onValueChange={(v) => setselectModel(v)} className='flex RadioGroup' >
                    <div className="flex items-center ">
                        <RadioGroupItem id="Manual" value="Manual" disabled={budgetisFinished}  />
                        <label htmlFor="Manual" className={`flex ${selectModel === 'Manual' ? 'active':''}`} >
                            <Pointer className='w-[16px] h-[16px]' />
                            Manual</label>
                    </div>
                    <div className="flex items-center">
                        <RadioGroupItem id="Auto" value="Auto" disabled={budgetisFinished}/>
                        <label htmlFor="Auto" className={`flex ${selectModel === 'Auto' ? 'active':''}`}><BotMessageSquare className='w-[16px] h-[16px]' />Auto</label>
                    </div>
                </RadioGroup>
            </div>
            {/* budget组件 */}
            {
                selectModel === 'Auto' && <div className="SetBudgetBox w-full">
                    <hr />
                    <div className="firstLabel flex">
                        {
                            error ? <CircleX className='iconerrorFinish'></CircleX> : 
                            budgetisFinished ? <>
                            <CircleCheck className='iconFinish' ></CircleCheck>
                           </> : <div className="numberShow">1</div>
                        }
                        Confirm the budget first, then transfer me the money
                    </div>
                    <div className="flex  w-full budgetContainer">
                        <div className="w-[375px] flex-[1]">
                            <span>Set Budget</span>
                            <Input
                                type="number"
                                value={budget}
                                onChange={e => setBudget(e.target.value)}
                                className="w-[375px] h-[40px]"
                                placeholder="Please neter amount"
                                disabled={budgetisFinished}
                            />
                        </div>
                        <div className="w-[375px] flex-[1]">
                            <span>Set Deadline</span>
                            <EndTimeFilter endDate={deadlineAt}
                                disabled={budgetisFinished}
                                onEndDateChange={setDeadlineAt} displayMode="full"  ></EndTimeFilter>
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
            }
            {/* 选择地址组件 */}
            {
                selectModel === 'Auto' && isShowAddress && <>
                    <div className="addressDomContainer">
                        {
                            isShowLoading ? <Loading /> : <CardDescription className='p-0'>
                                {!(isAddNew) && (
                                    <div className="flex items-center w-full gap-2" style={{ padding: '0' }}>
                                        <Label className="ShopLabelText flex ">
                                            {
                                                addressSelectFinished ? <><CircleCheck className='iconFinish' ></CircleCheck></> : <div className="numberShow">2</div>
                                            }

                                            Choose Recipient address or create one:</Label>
                                        <DropdownMenu open={isOpen} onOpenChange={setIsOpen}>
                                            <DropdownMenuTrigger asChild disabled={addressSelectFinished} >
                                                <Button variant="outline" className='ShopMarkSelectLabel px-2 py-1' >
                                                    {selectedLabel || "Pick up an address"}

                                                    {isOpen ? <ChevronUp className="h-4 w-4 text-gray-500" /> : <ChevronDown className="h-4 w-4 text-gray-500" />}
                                                </Button>

                                            </DropdownMenuTrigger>
                                            <DropdownMenuContent className='ShopConfirmDropdownMenuContent'>
                                                {options.length > 0 ? (
                                                    <DropdownMenuGroup className='ShopDropContentDom'>
                                                        {
                                                            options.map((option) => (
                                                                <DropdownMenuItem
                                                                    key={option.value}
                                                                    onSelect={() => handleSelect(option.value, option.label)}
                                                                    className={selectedValue === option.value ? "activeItem DropItemMenu " : " DropItemMenu"}
                                                                >
                                                                    {option.label}
                                                                </DropdownMenuItem>
                                                            ))
                                                        }


                                                    </DropdownMenuGroup>
                                                ) : (
                                                    <DropdownMenuItem disabled>No addresses available</DropdownMenuItem>
                                                )}
                                                <DropdownMenuSeparator className='DropLine' />
                                                <DropdownMenuItem onSelect={handleAddNew} className='DropCenter flex items-center center justify-center DropItemMenuAdd' >
                                                    <Plus />
                                                    Add new
                                                </DropdownMenuItem>
                                            </DropdownMenuContent>

                                        </DropdownMenu>

                                    </div>
                                )}
                                {isAddNew && (
                                    <>
                                        <div style={{ padding: '0' }}>
                                            <div className="ShopMarkTopInfo">
                                                <div className="mr-3" style={{ marginRight: '16px' }}>
                                                    <Label htmlFor="txtName" className="ShopConfirmLabelText">Name:</Label>&nbsp;
                                                    <Input id="txtName" className={{}} value={txtName} onChange={handleName} required /> {/* Add required attribute */}
                                                    {errors.name && <p className="text-red-500 text-sm mt-1">{errors.name}</p>} {/* Display error */}
                                                </div>

                                                <div>
                                                    <Label htmlFor="txtMobile" className="ShopConfirmLabelText">Mobile Phone:</Label>&nbsp;
                                                    <Input id="txtMobile" value={txtMobile} onChange={handleMobile} required /> {/* Add required attribute */}
                                                    {errors.mobile && <p className="text-red-500 text-sm mt-1">{errors.mobile}</p>} {/* Display error */}

                                                </div>
                                            </div>
                                            <div className="ShopMarkBottomInfo  " style={{ paddingTop: '20px' }}>
                                                <Label htmlFor="txtAddress" className="ShopConfirmLabelText">Address:</Label>&nbsp;
                                                <Input id="txtAddress" value={txtAddress} onChange={handleAddress} required /> {/* Add required attribute */}
                                                {errors.address && <p className="text-red-500 text-sm mt-1">{errors.address}</p>} {/* Display error */}
                                            </div>
                                        </div>
                                        <div className="flex pt-[20px]">
                                            <Button onClick={handleSave} className='buyButton w-[160px] h-[40px]' style={{ width: '160px', height: '40px', margin: ' 0 20px 0 0' }}>Save New Address</Button>
                                            <Button onClick={handleCancleSave} className='buyButton  h-[40px]' >Cancel</Button>
                                        </div>
                                    </>
                                )}
                                <br />
                                {!isAddNew && (
                                    <>
                                        <Label className="ShopLabelValueText   " style={{ padding: '14px 0 0 0' }} >Recipient information:</Label>
                                        {selectedAddressDetails ? (
                                            <div style={{ padding: '16px 0 0px 0' }}>
                                                <div className="shopRecipientDom">
                                                    <div className="userDom" style={{ marginBottom: '12px' }}>
                                                        <span>{selectedAddressDetails.consignee}</span>
                                                        <span>{truncateNumber(selectedAddressDetails.mobile)}</span>
                                                    </div>
                                                    <div className="addressDom" style={{ marginBottom: '12px' }}>
                                                        {selectedAddressDetails.addr}
                                                    </div>
                                                </div>
                                                {
                                                    !isConfirmClicked &&  <Button
                                                    onClick={handleConfirm}
                                                    disabled={isConfirmClicked}
                                                    className='buyButton w-[100px] h-[40px] ml-auto'
                                                >
                                                    Confirm
                                                </Button>
                                                }
                                               
                                            </div>
                                        ) : (
                                            <p style={{ padding: '20px 0' }}>No address selected. Please choose one from the dropdown or add a new one.</p>
                                        )}
                                    </>
                                )}
                            </CardDescription>
                        }



                    </div>

                </>
            }

        </div>
    );
}