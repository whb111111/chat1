import type React from "react"

import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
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


export default function SelectAddress() {
    const [addresses, setAddresses] = useState([
        {
            id: "1",
            name: "add1",
            mobile: "123***3456",
            desc: "beijing",
        },
    ])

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

    const options = addresses.map((addr) => ({
        value: addr.id,
        label: addr.desc,
    }))

    const selectedAddressDetails = addresses.find((addr) => addr.id === selectedValue)

    const truncateNumber = (number) => {
        if (number.length <= 8) return number
        return number.substring(0, 3) + "***" + number.substring(number.length - 4)
    }

    const handleSelect = (value, label) => {
        setSelectedValue(value)
        setSelectedLabel(label)
        setIsOpen(false)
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

        const newAddress = {
            id: Date.now().toString(),
            name: txtName,
            mobile: txtMobile,
            desc: txtAddress,
        }

        setAddresses([...addresses, newAddress])
        setSelectedValue(newAddress.id)
        setSelectedLabel(newAddress.desc)

        // Reset form
        setTxtName("")
        setTxtMobile("")
        setTxtAddress("")
        setErrors({})
        setIsAddNew(false)
    }
    return (
        <div className="">
            <CardDescription className='p-0'>
                {!(isAddNew || isConfirm) && (
                    <div style={{ padding: ' 0' }}>
                        <Label className="ShopLabelText">Choose Recipient address or create one:</Label>
                        &nbsp;&nbsp;
                        <DropdownMenu open={isOpen} onOpenChange={setIsOpen}>
                            <DropdownMenuTrigger asChild>
                                <Button variant="outline" className='ShopMarkSelectLabel px-2 py-1' >
                                    {selectedLabel || "Pick up an address"}

                                    {isOpen ? <ChevronUp className="h-4 w-4 text-gray-500" /> : <ChevronDown className="h-4 w-4 text-gray-500" />}
                                </Button>

                            </DropdownMenuTrigger>
                            <DropdownMenuContent className='ShopConfirmDropdownMenuContent'>
                                {/* <DropdownMenuLabel>Reserved Addresses</DropdownMenuLabel> */}
                                {/* <DropdownMenuSeparator /> */}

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

                        <Button onClick={handleSave} className='buyButton w-[160px] h-[40px]' style={{ width: '160px', height: '40px', margin: '20px 0' }}>Save New Address</Button>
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
                                        <span>{selectedAddressDetails.name}</span>
                                        <span>{truncateNumber(selectedAddressDetails.mobile)}</span>
                                    </div>
                                    <div className="addressDom">
                                        {selectedAddressDetails.desc}
                                    </div>
                                </div>
                            </div>
                        ) : (
                            <p style={{ padding: '20px 0' }}>No address selected. Please choose one from the dropdown or add a new one.</p>
                        )}
                    </>
                )}
            </CardDescription>


        </div>
    );
}