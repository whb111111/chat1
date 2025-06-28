import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingPayment() {
  // Destructure the new props for image and updated description
  const { qr_url, status, order_id } = props;
  function resolve_status_response(p_status) {
    switch(p_status) {
      case "init":
        return {"title": "请扫描二维码完成支付", "response": (<img src={qr_url} alt="QR for payment" className="w-full h-auto mb-4 rounded-md object-cover" />)}
      case "finish":
        return {"title": "支付完成", "response": (<p>交易编号:{order_id}</p>)};
      case "canceled":
        return {"title": "支付取消", "response": (<p>操作超时，交易取消。</p>)};
      case "failed":
        return {"title": "支付失败", "response": (<p>未知异常，交易失败。</p>)};
    }
  }
  current_response = resolve_status_response(status);
  console.log(current_response);
  return (
    <Card className="w-[300px]"> {/* Add Tailwind CSS classes for styling */}
      <CardHeader>
        <CardTitle>
          {current_response.title}
        </CardTitle>
      </CardHeader>
      <CardContent>
        {current_response.response}
      </CardContent>
      <CardFooter>
      </CardFooter>
    </Card>
  );
}