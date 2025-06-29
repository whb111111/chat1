import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label'
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingMart() {
  // Destructure the new props for image and updated description
  const { id, brand, name, type, price, shop, image_url, os, screen, storage, memory, weight } = props;

  const handleConfirm = (event, id) => {
    callAction(Object.assign({"name": "shopping_confirm", "payload": {"id": id}}))
  }

  return (
    <Card className="w-[300px]"> {/* Add Tailwind CSS classes for styling */}
      <CardHeader>
        <CardTitle>{name}</CardTitle>
      </CardHeader>
      <CardContent>
        <img src={image_url} alt="Description of the image" className="w-full h-auto mb-4 rounded-md object-cover" />
        <p>Basic Information：</p>
        <hr />
        <p><Label>Model：</Label><span>{type}</span></p>
        <p><Label>Brand：</Label><span>{brand}</span></p>
        <p><Label>Price：</Label><span style={{"color": "red"}}>￥{price}</span></p>
        <br />
        <p>Detail Information：</p>
        <hr />
        <p><Label>OS：</Label><span>{os}</span></p>
        <p><Label>Screen Size：</Label><span>{screen}</span></p>
        <p><Label>Memory：</Label><span>{memory}</span></p>
        <p><Label>Storage：</Label><span>{storage}</span></p>
        <p><Label>Weight：</Label><span>{weight}</span></p>
        <br/>
        <Button onClick={event=>handleConfirm(event, id)}>Buy</Button>
      </CardContent>
      <CardFooter>
        <p><Label>Merchant：</Label>{shop}</p>
      </CardFooter>
    
    </Card>
  );
}