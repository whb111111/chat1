import React from "react"
import { CardTitle, CardDescription } from "@/components/ui/card";

export default function OrderShow() {
    const { order_confirm_info } = props;
    const specsArray = Object.entries(order_confirm_info);

    return (
        <div className="">
            <CardDescription className="m-0">
                <CardTitle className="ShopMarkDes ">Order placed automatically for you:</CardTitle>
                <div className='ShopMarkDesContent1' >
                    {specsArray.map(([key, value]) =>
                        <p className="mb-2">
                            <div className="ShopLabelText  w-[144px]" style={{ width: '144px' }}>{key}</div>
                            <span className='ShopLabelValueText' >{value}</span>
                        </p>
                    )}
                </div>
                <CardTitle  className="ShopMarkDes pt-[20px]"> (Please review in your order list) </CardTitle>
            </CardDescription>
        </div>
    )
}