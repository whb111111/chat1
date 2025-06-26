import { useState } from 'react'
import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingCheckout() {
  // Destructure the new props for image and updated description
  const { id, name, type, brand, price } = props;
  const [ isVisible, setVisible ] = useState(true);

  function handleCheckout() {
    setVisible(false);
    callAction(Object.assign({name: "shopping_checkout", payload: {"id": id, "price": price}}))
  }

  return (
    <Card className="w-[100px]"> {/* Add Tailwind CSS classes for styling */}
      <CardHeader>
        <CardTitle>结算 1件 商品 {name} </CardTitle>
      </CardHeader>
      <CardContent>
        <p><label>ID:</label><span>{id}</span></p>
        <p><label>型号：</label><span>{type}</span></p>
        <p><label>品牌：</label><span>{brand}</span></p>
        <p><label>价格：</label><span style={{"color": "red"}}>￥{price}</span></p>
      </CardContent>
      <CardFooter>
        <Button className={isVisible ? "": "hidden"}  onClick={handleCheckout}>确认结算</Button>
      </CardFooter>
    </Card>
  );
}