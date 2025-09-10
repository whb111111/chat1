import React from "react"
import { CardTitle, CardDescription, CardHeader } from "@/components/ui/card";
import { Label } from '@/components/ui/label';
import { Info, } from "lucide-react"
export default function OrderShow() {
    const { order_confirm_info } = props;
    console.log(props, 'props');
    const specsArray = Object.entries(order_confirm_info);
    const truncateNumber = (number) => {
        if (!number || number.length < 3) return '--'
        return `${number.slice(0, 3)}***${number.slice(-4)}`
    }
    return (
        <div className="OrderShow">
            <CardHeader className='p-0'>
                <CardTitle className='ShopConfirmCardTit p-3'>Order placed automatically for you</CardTitle>
            </CardHeader>
            <CardDescription className="m-0">
                <div className='ShopMarkDesContent pt-[20px]'>
                    <p className="mb-1">
                        <div className="ShopLabelText">Order No</div>
                        <Label className='ShopLabelValueText'>{order_confirm_info.Order}</Label></p>
                    <p className="mb-1">
                        <div className="ShopLabelText">Payment</div>
                        <Label className='ShopLabelValueText1' >{order_confirm_info.pay_method || '--'}</Label></p>
                </div>
                <hr style={{ margin: '20px 0' }} />

                <div className="goodsDetail flex items-center  ">
                    <img
                        src={order_confirm_info.ImageUrl || ''}
                        alt={name}
                        width={80}
                        style={{ margin: '0 24px 0px 0' }}
                        className=" object-cover"
                    />
                    <div className="goodsDetail flex flex-col">
                        <div> {order_confirm_info?.Product || '--'}</div>
                    </div>
                    <div className="flex flex-col items-end goodsDetailInfo">
                        <span className="text-lg font-semibold">¥{order_confirm_info.Price || '--'}</span>
                        <span className="text-sm text-gray-500">×1</span>
                    </div>
                </div>
                <hr style={{ margin: '20px 0' }} />

                <Label className="ShopLabelValueText" style={{ padding: 0, display: 'inline-block' }}>Recipient information:</Label>
                <div style={{ padding: '16px 0 24px 0' }}>
                    <div className="shopRecipientDom">
                        <div className="userDom">
                            <span>{order_confirm_info.username}</span>
                            <span>{truncateNumber(order_confirm_info.Mobile)}</span>
                        </div>
                        <div className="addressDom">
                            {order_confirm_info.Address}
                        </div>
                    </div>
                </div>
                <div className="ViewOrderDom flex items-center">
                  <Info style={{ width: '16px', height: '16px', marginRight: "6px" }} />
                    Please review in your order list </div>
            </CardDescription>
        </div>
    )
}
