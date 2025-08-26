// public/elements/OrderList.jsx
import { useCallback, useEffect, useState } from 'react';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion';
import { MapPinHouse, Forklift, ChevronDown, ChevronUp, ChevronLeft, ChevronRight, PackageCheck } from 'lucide-react';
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
  const [currentPage, setCurrentPage] = useState(1);
  const itemsPerPage = 5; // Display 5 cards per page

  // Ensure props is an array
  const agents = Array.isArray(items) ? items : [];

  // Calculate pagination data
  const totalPages = Math.ceil(agents.length / itemsPerPage);
  const startIndex = (currentPage - 1) * itemsPerPage;
  const endIndex = startIndex + itemsPerPage;
  const currentAgents = agents.slice(startIndex, endIndex);

  // Pagination control function
  const goToPage = (page) => {
    setCurrentPage(Math.max(1, Math.min(page, totalPages)));
  };

  return (
    <Accordion type="single" collapsible className="orderListContainer">
      <h2 className="text-xl font-bold mb-4">
        <span> My Orders</span>
        <span> Page {currentPage} of {totalPages} </span>
      </h2>
      {currentAgents.map((order) => (
        <AccordionCard order={order}></AccordionCard>
      ))}
      {/* Pagination controls */}
      {totalPages > 1 && (
        <div className="flex  items-center gap-2 mt-6" style={{ justifyContent: 'flex-end' }}>
          <Button
            variant="outline"
            size="sm"
            onClick={() => goToPage(currentPage - 1)}
            disabled={currentPage === 1}
          >
            <ChevronLeft className="h-4 w-4" />
            Previous
          </Button>

          {/* Page number buttons */}
          <div className="flex gap-1">
            {Array.from({ length: totalPages }, (_, i) => i + 1).map((page) => (
              <Button
                key={page}
                variant={currentPage === page ? "default" : "outline"}
                size="sm"
                onClick={() => goToPage(page)}
                className="min-w-[40px]"
              >
                {page}
              </Button>
            ))}
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={() => goToPage(currentPage + 1)}
            disabled={currentPage === totalPages}
          >
            Next
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      )}
    </Accordion>
  );
}


function AccordionCard({ order }) {
  const [isExpanded, setIsExpanded] = useState(false);
  const getStatusBadge = (status) => {
    const statusConfig = {
      "Pending Payment": { color: "orderstatus orderstatus1", text: "Pending Payment" },
      "Delivered": { color: "orderstatus orderstatus2", text: "Delivered" },
      "Paid": { color: "orderstatus orderstatus3", text: "Paid" },
      "Cancelled": { color: "orderstatus orderstatus4", text: "Cancelled" }
    }
    const config = statusConfig[status] || { color: "", text: status || "" };
    return (
      <div className={config.color}>
        {config.text}
      </div>
    )
  }
  const Token = localStorage.getItem('TOKEN') || ''
  const FetchUrl = `https://avatar.sr007.com`
  const [trackList, settrackList] = useState([])
  const [totalItemsNum, settotalItemsNum] = useState(0)
  const truncateNumber = (number) => {
    if (!number || number.length < 4) return number;
    return `${number.slice(0, 3)}***${number.slice(-4)}`
  }
  const getLogisticsTrackList = useCallback(
    async (orderId) => {
      try {
        const params = new URLSearchParams();
        params.append('orderId', orderId);   
        const response = await fetch(`${FetchUrl}/mall4cloud_order/p/myOrder/ua/get_logistics_track_by_orderid`, {
         method: 'POST',
         headers: {
         'Content-Type': 'application/json',
         "Authorization": Token,
         "Token": Token
        },
        body: JSON.stringify({
         "orderId": orderId // 确保键名正确
      })
})
        console.log(response, 'response');
        if (response.ok && response.status === 200) {
          const result = await response.json();
          console.log(result, 'result');
          const logistics_track = result.data.logisticsTrack
          console.log(logistics_track, 'logistics_track');
          if (logistics_track) {
            console.log(logistics_track, 'logistics_track1');
            let data = JSON.parse(logistics_track)
            console.log(data, 'data');
            console.log(isExpanded, 'isExpanded');
            settotalItemsNum(data.length)
            if (isExpanded) {
              settrackList(data)
            } else {
              settrackList(data.slice(0, 1))

            }

          }
        } else {
          throw new Error('Network response was not ok');
        }

      } catch (error) {
        throw new Error('Network response was not ok');
      }
    },
    [isExpanded],
  )


  const handleTriggerClick = (id) => {
    setIsExpanded(!isExpanded)
    getLogisticsTrackList(id)
  }

  return (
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
        <div className="flex OrderListHeaderInfo">
          <img
            src={order.details.image_url}
            alt={order.details.name}
            width={72}
            className=" object-cover"
          />
          <div className="goodsDetail flex flex-col">
            <div> {order.details.name}</div>
            <AccordionTrigger className=" hover:no-underline justify-center underLine" onClick={() => {
              handleTriggerClick(order.id)
            }}  >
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
            <h3 className="text-md font-bold mb-2">  <MapPinHouse style={{ width: '16px', height: '16px', marginRight: '4px' }} /> Recipient information</h3>
            <p className='RecipientItem'>
              <div className="value">{order.receiver.name}</div>
              <div className="value">{order.receiver.phone && truncateNumber(order.receiver.phone)}</div>
            </p>
            <p className='RecipientItem'>
              <div className="label">{order.receiver.address}</div>
            </p>
          </div>
          {
            order.details.status !== 'Pending Payment' && <div className='LogisticalDom'>
              <h3 className="text-md font-bold mb-2"><Forklift style={{ width: '16px', height: '16px', marginRight: '4px' }} /> Logistical Info</h3>
              <p className='LogisticalItem'>
                <div className="value">{order.logistics.name}</div>
                <div className="value">{order.logistics.number}</div>
              </p>
              {/* <p className='LogisticalItem'>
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
            </p> */}

              {/* <p className='LogisticalInfo'>{order.logistics.track.context}</p> */}

            </div>
          }


        </div>
        <div className="trackListDom">

          {
            trackList.map((item, index) => {
              const isLast = index === trackList.length - 1
              return (
                <div key={index} className="trackListItem transition-all duration-500 ease-in-out"
                  style={{
                    transitionDelay: `${(index - 1) * 100}ms`,
                  }}
                >
                  {/* Timeline line */}
                  {!isLast && <div className={`absolute  h-full timeLine transition-all duration-300 ${!isLast ? "h-full opacity-100" : "h-0 opacity-0"
                    }`} />}
                  {/* Timeline dot */}
                  <div
                    className={`relative z-10 flex items-center justify-center dotDom ${index === 0 ? 'active' : ''} `}
                  >
                    <div className={``} />
                  </div>
                  {/* Content */}
                  <div className="content">
                    <div className={`flex  items-center ${index == 0 ? 'activeItemDom' : ''} `}>
                      <div className={`status`}>
                        {/* { index === 0 &&  <PackageCheck  /> } */}
                        {item.status}</div>
                      <div className={`ftime`}>{item.ftime}</div>
                    </div>
                    <p className="context">
                      {item.context}
                    </p>
                  </div>

                </div>
              )
            })
          }



        </div>
        {/* Expand/Collapse Button */}
        {
          totalItemsNum > 1 && (
            <button
              onClick={
                () => {
                  setIsExpanded(!isExpanded)
                  getLogisticsTrackList(order.id)
                }
              }
              className="w-full flex items-center justify-center viewMoreDom"
            >
              <span> {
                isExpanded ? ' View more logistics information ' : 'Hide the logistics information'
                
                } </span>
              {
                isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />
              }
            </button>
          )
        }





      </AccordionContent>
    </AccordionItem>
  );
}