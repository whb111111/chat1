import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { useState } from 'react';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingMart() {
  // Destructure the new props for image and updated description
  const { id, brand, name, price, shop, image_url, os, screen, storage, memory, weight } = props;

  const [ isConfirm, setConfirm ] = useState(false);

  const handleConfirm = (event, id) => {
    setConfirm(true)
    callAction(Object.assign({"name": "shopping_confirm", "payload": {"id": id}}))
  }

  return (
    <Card className="w-[300px]"> {/* Add Tailwind CSS classes for styling */}
      <CardHeader>
        <CardTitle>{name}</CardTitle>
      </CardHeader>
      <CardContent>
        <img src={image_url} alt="Description of the image" className="w-full h-auto mb-4 rounded-md object-cover" />
        <CardDescription>
          <p className="font-bold">Basic Information:</p>
          <hr />
          <p><Label>Model:</Label>&nbsp;<span>{name}</span></p>
          <p><Label>Brand:</Label>&nbsp;<span>{brand}</span></p>
          <p><Label>Price:</Label>&nbsp;<span style={{"color": "red"}}>￥{price}</span></p>
        </CardDescription>
        <br />
        <CardDescription>
          <p className="font-bold">Detail Information:</p>
          <hr />
          <p><Label>OS:</Label>&nbsp;<span>{os}</span></p>
          <p><Label>Screen Size:</Label>&nbsp;<span>{screen}</span></p>
          <p><Label>Memory:</Label>&nbsp;<span>{memory}</span></p>
          <p><Label>Storage:</Label>&nbsp;<span>{storage}</span></p>
          <p><Label>Weight:</Label>&nbsp;<span>{weight}</span></p>
          <p><Label>Merchant:</Label>&nbsp;<span>{shop}</span></p>
        </CardDescription>
      </CardContent>
      <CardFooter>
        {!isConfirm && (<Button onClick={event=>handleConfirm(event, id)}>Buy</Button>)}
      </CardFooter>
    </Card>
  );
}