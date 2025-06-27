import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingPayment() {
  // Destructure the new props for image and updated description
  const { qr_url, status, order_id } = props;

  return (
    <Card className="w-[300px]"> {/* Add Tailwind CSS classes for styling */}
      <CardHeader>
        <CardTitle>{status == "init" ? "请扫描二维码完成支付" : (status == "processing" ? "":"支付完成")}</CardTitle>
      </CardHeader>
      <CardContent>
        {status == "init" ?
        <img src={qr_url} alt="Description of the image" className="w-full h-auto mb-4 rounded-md object-cover" /> :
        status == "processing"? <p>支付进行中，请稍后...</p> : <p>交易编号:{order_id}</p>}
      </CardContent>
      <CardFooter>
      </CardFooter>
    
    </Card>
  );
}