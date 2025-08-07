// public/elements/OrderList.jsx
import { useEffect, useState } from 'react';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion';
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';

import { Card } from '@/components/ui/card'; // Import the Card component

export default function ShoppingOrderList() {
  const { items } = props;

  return (
    <div className="p-4 bg-gray-50 rounded-lg">
      <h2 className="text-xl font-bold mb-4">Order List</h2>
      <Accordion type="single" collapsible className="w-full">
        {items.map((order) => (
          <AccordionItem key={order.id} value={`item-${order.id}`}>
            <AccordionTrigger className="text-lg font-semibold">
              Order No.{order.id}
            </AccordionTrigger>
            <AccordionContent>
              <Table>                
                <TableHeader>
                  <TableRow>
                    <TableHead>Product</TableHead>
                    <TableHead className="w-[100px]">Quantity</TableHead>
                    <TableHead className="w-[100px]">Amount</TableHead>
                    <TableHead className="w-[100px]">Order Time</TableHead>
                    <TableHead className="w-[100px]">Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  <TableRow>
                    <TableCell className="font-medium">  
                      <img
                        src={order.details.image_url}
                        alt={order.details.name}
                        className="h-12 w-12 object-cover"
                      />
                      <br/>
                      <div className="font-bold">{order.details.name}</div>
                    </TableCell>
                    <TableCell>{order.details.quantity}</TableCell>
                    <TableCell>{order.details.amount}</TableCell>
                    <TableCell>{order.details.order_time}</TableCell>
                    <TableCell>{order.details.status}</TableCell>
                  </TableRow>
                </TableBody>
              </Table>
              <hr />
              <div className="mt-4 p-4 bg-gray-100 rounded-lg">
                <h3 className="text-md font-bold mb-2">Receiver Info</h3> 
                <Table>
                  <TableHeader>
                    <TableRow>
                        <TableHead>Name</TableHead>
                        <TableHead className="w-[100px]">Address</TableHead>
                        <TableHead className="w-[100px]">Phone</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    <TableRow>
                        <TableCell>{order.receiver.name}</TableCell>
                        <TableCell>{order.receiver.address}</TableCell>
                        <TableCell>{order.receiver.phone}</TableCell>
                    </TableRow>
                  </TableBody>
                </Table>
              </div>
              <div className="mt-4 p-4 bg-gray-100 rounded-lg">
                <h3 className="text-md font-bold mb-2">Logistical Info</h3>
                <p>Tracking Number: {order.logistics.number}</p>
                <p>Carrier: {order.logistics.name}</p>
                <Table>
                    <TableHeader>
                    <TableRow>
                        <TableHead>Time</TableHead>
                        <TableHead className="w-[100px]">Delivered time</TableHead>
                        <TableHead className="w-[100px]">Status</TableHead>
                    </TableRow>
                    </TableHeader>
                    <TableBody>
                    <TableRow>
                        <TableCell>{order.logistics.track.time}</TableCell>
                        <TableCell>{order.logistics.track.ftime}</TableCell>
                        <TableCell>{order.logistics.track.status}</TableCell>
                    </TableRow>
                  </TableBody>
                </Table>
                <p>{order.logistics.track.context}</p>
              </div>
            </AccordionContent>
          </AccordionItem>
        ))}
      </Accordion>
    </div>
  );
}