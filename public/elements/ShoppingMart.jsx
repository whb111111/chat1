import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingSearch() {
  // Destructure the new props for image and updated description
  const { id, brand, name, type, price, shop, image_url } = props;

  const handleShowDetails = (event, id) => {
    callAction(Object.assign({"name": "shopping_show_details", "payload": {"id": id}}))
  }

  const handleCheckout = (event, id) => {
    callAction(Object.assign({"name": "shopping_checkout", "payload": {"id": id}}))
  }

  return (
    <Card className="w-[300px]"> {/* Add Tailwind CSS classes for styling */}
      <CardHeader>
        <CardTitle>{name}</CardTitle>
      </CardHeader>
      <CardContent>
        <img src={image_url} alt="Description of the image" className="w-full h-auto mb-4 rounded-md object-cover" />
        <p><label>型号：</label><span>{type}</span></p>
        <p><label>品牌：</label><span>{brand}</span></p>
        <p><label>价格：</label><span style={{"color": "red"}}>￥{price}</span></p>
        <Button onClick={event=>handleShowDetails(event, id)}>查看详情</Button>&nbsp;&nbsp;<Button onClick={event=>handleCheckout(event, id)}>支付结算</Button>
      </CardContent>
      <CardFooter>
        <p><label>商家：</label>{shop}</p>
      </CardFooter>
    
    </Card>
  );
}