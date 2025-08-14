// public/elements/OrderList.jsx
import { useEffect, useState } from 'react';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion';
import { MapPinHouse,Forklift } from 'lucide-react';
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Button } from '@/components/ui/button';

import { Badge } from "@/components/ui/badge"
import { Card, CardContent } from '@/components/ui/card'; // Import the Card component

export default function ShoppingOrderList() {
  const { items } = props;

  console.log(items, 'items');
  // 1 Pending Payment 2 Paid 11 Deliveried 7 Cancelled
  const getStatusBadge = (status) => {
    const statusConfig = {
      "Pending Payment": { color: "orderstatus orderstatus1", text: "Pending Payment" },
      "Delivered": { color: "orderstatus orderstatus2", text: "Delivered" },
      "Paid": { color: "orderstatus orderstatus3", text: "Paid" },
      "Cancelled": { color: "orderstatus orderstatus4", text: "Cancelled" }
    }

    const config = statusConfig[status]

    return (
      <div className={config.color}>
        {config.text}
      </div>
    )
  }
  const cookies = document.cookie;

  // 解析 Cookie
  function getCookieValue(name) {
    const value = `; ${cookies}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
  }

  // 获取 cl_access_token 的值
  const clAccessToken = getCookieValue('cl_access_token');
  // const Authorization = clAccessToken ? `Bearer ${clAccessToken}` : ''
  const Token = `55502f40dc8b7c769880b10874abc9d0`
  const FetchUrl = ``

    const getLogisticsTrackList = async (orderId) => {
    try {
      const response = await fetch(`${FetchUrl}/app/index/order/logistics_track_list?orderid=${orderId}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
           "Token": Token
        },
        // body: JSON.stringify({
        //   agent_id: id,
        // }),
      })
      if (response.ok && response.status === 200) {
       
      } else {
        throw new Error('Network response was not ok');
      }

    } catch (error) {
      throw new Error('Network response was not ok');
    }
  }




  return (
    <Accordion type="single" collapsible className="orderListContainer">
      <h2 className="text-xl font-bold mb-4">My Orders</h2>
      {items.map((order) => (
        <AccordionItem key={order.id} value={order.id} className="OrderListHeaderItem ">
          <div className="OrderListItemShowDom">
            {/* Order Header */}
            <div className="flex items-center justify-between OrderListHeaderTop " >
              <div className="flex items-center OrderListHeaderTopText">
                <span style={{ marginRight: '24px' }}>Order No:{order.id}</span>
                <span> {new Date(order.details.order_time).toLocaleString()}</span>
              </div>
              {getStatusBadge(order.details.status)}
            </div>

            {/* Product Info */}
            <div className="flex items-center  OrderListHeaderInfo">
              <img
                src={order.details.image_url}
                alt={order.details.name}
                width={72}
                className=" object-cover"
              />
              <div className="goodsDetail flex flex-col">
                <div> {order.details.name}</div>
                <AccordionTrigger className=" hover:no-underline justify-center underLine">
                  <div />
                </AccordionTrigger>
              </div>
              <div className="flex flex-col items-end goodsDetailInfo">
                <span className="text-lg font-semibold">¥{order.details.amount}</span>
                <span className="text-sm text-gray-500">×{order.details.quantity}</span>
              </div>
            </div>
          </div>
          <AccordionContent className="px-6 pb-6">
            <div className="AccordionContent">
              <div className="RecipientConDom">
                <h3 className="text-md font-bold mb-2">  <MapPinHouse style={{width:'16px',height:'16px',marginRight:'4px'}} /> Recipient information</h3>
                <p className='RecipientItem'>
                  <div className="label">Name</div>
                  <div className="value">{order.receiver.name}</div>
                </p>
                <p className='RecipientItem'>
                  <div className="label">Address</div>
                  <div className="value">{order.receiver.address}</div>
                </p>
                <p className='RecipientItem'>
                  <div className="label">Phone</div>
                  <div className="value">{order.receiver.phone}</div>
                </p>
              </div>

              <div className='LogisticalDom'>
                <h3 className="text-md font-bold mb-2"><Forklift style={{width:'16px',height:'16px',marginRight:'4px'}} /> Logistical Info</h3>
                <p className='LogisticalItem'>
                  <div className="label">Logistical Info</div>
                  <div className="value">{order.logistics.number}</div>
                </p>
                <p className='LogisticalItem'>
                  <div className="label">Carrier</div>
                  <div className="value">{order.logistics.name}</div>
                </p>
                <p className='LogisticalItem'>
                  <div className="label">Time</div>
                  <div className="value">{order.logistics.track.time}</div>
                </p>
                <p className='LogisticalItem'>
                  <div className="label">Delivered time</div>
                  <div className="value">{order.logistics.track.ftime}</div>
                </p>
                <p className='LogisticalItem'>
                  <div className="label">Status</div>
                  <div className="value">{order.logistics.track.status}</div>
                </p>
                <p className='LogisticalInfo'>{order.logistics.track.context}</p>

              </div>

            <Button onClick={event => getLogisticsTrackList(order.id)} className='w-[120px] h-[40px]' >OrderLIst</Button>
            </div>
          </AccordionContent>
        </AccordionItem>
      ))}
    </Accordion>
  );
}