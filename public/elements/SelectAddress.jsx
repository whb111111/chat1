import React from "react"

import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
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
import { Plus, ChevronDown, ChevronUp } from "lucide-react"
import { useChatInteract } from "@chainlit/react-client"
import { v4 as uuidv4 } from 'uuid';

export default function SelectAddress() {
    const { Token ,wallet_address} = props;
    const BASE_MALL_URL = "https://avatar.sr007.com"

    const [isShowLoading, setisShowLoading] = useState(true)

    const [addresses, setAddresses] = useState([])
    const [options, setOptions] = useState([]);

    const [selectedValue, setSelectedValue] = useState("")
    const [selectedLabel, setSelectedLabel] = useState("")
    const [isAddNew, setIsAddNew] = useState(false)
    const [isOpen, setIsOpen] = useState(false)
    const [isConfirmClicked, setIsConfirmClicked] = useState(false) // 新增：跟踪确认按钮是否已点击

    // Form fields
    const [txtName, setTxtName] = useState("")
    const [txtMobile, setTxtMobile] = useState("")
    const [txtAddress, setTxtAddress] = useState("")
    const [errors, setErrors] = useState({})
    const selectedAddressDetails = addresses.find((addr) => addr.addrId === selectedValue)
    const { sendMessage } = useChatInteract();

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
                callAction({
                    name: "SelectAddress",
                    payload: {
                        addrid:data.addrid,
                        username:data.consignee,
                        address: data.addr,
                        mobile:  data.mobile,
                        userid:data.userId
                    }
                });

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
                        addrid:addrid,
                        username:username,
                        address: address,
                        mobile:  mobile
                    }
                });

        setIsConfirmClicked(true) // 设置确认按钮已点击

       // sendMessage(message, []);
    }

    return (
        <div className="">
            {
                isShowLoading ?  <Loading /> :   <CardDescription className='p-0'>
                {!(isAddNew ) && (
                    <div className="flex items-center w-full gap-2" style={{ padding: '0' }}>
                        <Label className="ShopLabelText">Choose Recipient address or create one:</Label>
                        <DropdownMenu open={isOpen} onOpenChange={setIsOpen}>
                            <DropdownMenuTrigger asChild>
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
                        <Button 
                            onClick={handleConfirm} 
                            disabled={isConfirmClicked}
                            className='buyButton w-[160px] h-[40px] ml-auto' 
                            style={{ width: '160px', height: '40px' }}
                        >
                            {isConfirmClicked ? 'Confirmed' : 'Confirm'}
                        </Button>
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
                            <Button onClick={handleCancleSave} className='buyButton w-[160px] h-[40px]' style={{ width: '160px', height: '40px', margin: '0' }}>Cancel</Button>
                        </div>
                    </>
                )}

                <br />

                {!isAddNew && (
                    <>
                        <Label className="ShopLabelValueText   " style={{ padding: '14px 0 0 0' }} >Recipient information:</Label>
                        {selectedAddressDetails ? (
                            <div style={{ padding: '16px 0 20px 0' }}>
                                <div className="shopRecipientDom">
                                    <div className="userDom">
                                        <span>{selectedAddressDetails.consignee}</span>
                                        <span>{truncateNumber(selectedAddressDetails.mobile)}</span>
                                    </div>
                                    <div className="addressDom">
                                        {selectedAddressDetails.addr}
                                    </div>
                                </div>
                            </div>
                        ) : (
                            <p style={{ padding: '20px 0' }}>No address selected. Please choose one from the dropdown or add a new one.</p>
                        )}
                    </>
                )}
            </CardDescription>
            }
          


        </div>
    );
}