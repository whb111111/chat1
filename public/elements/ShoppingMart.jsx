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
        <p>基本信息：</p>
        <hr />
        <p><Label>型号：</Label><span>{type}</span></p>
        <p><Label>品牌：</Label><span>{brand}</span></p>
        <p><Label>价格：</Label><span style={{"color": "red"}}>￥{price}</span></p>
        <br />
        <p>详细参数：</p>
        <hr />
        <p><Label>操作系统：</Label><span>{os}</span></p>
        <p><Label>屏幕尺寸：</Label><span>{screen}</span></p>
        <p><Label>内存：</Label><span>{memory}</span></p>
        <p><Label>存储：</Label><span>{storage}</span></p>
        <p><Label>重量：</Label><span>{weight}</span></p>
        <br/>
        <Button onClick={event=>handleConfirm(event, id)}>购买</Button>
      </CardContent>
      <CardFooter>
        <p><Label>商家：</Label>{shop}</p>
      </CardFooter>
    
    </Card>
  );
}