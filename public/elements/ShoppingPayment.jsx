import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Label } from '@/components/ui/label';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingPayment() {
  // Destructure the new props for image and updated description
  const { qr_url, status, order_id, name, price, username, address, mobile} = props;
  function resolve_status_response(p_status) {
    switch(p_status) {
      case "init":
        return {"title": "Please scan the QR code to complete the payment.", "response": (<div className="flex justify-center"><img src={qr_url} alt="QR for payment" className="w-[50px] h-auto mb-4 rounded-md object-cover" /></div>)}
      case "finish":
        return {"title": "Payment completed", "response": (<p>Order No.{order_id}</p>)};
      case "canceled":
        return {"title": "Payment canceled", "response": (<p>Operation timed out, transaction canceled.</p>)};
      case "failed":
        return {"title": "Payment failed", "response": (<p>Unknown error, transaction failed.</p>)};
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
        <br />
        {status == "finish" && (
        <CardDescription>
          <Label>Product Name:</Label><span>{name}</span><br />
          <Label>Quantity:</Label><span>1</span><br />
          <Label>Amount:</Label><span style={{"color": "red"}}>${price}</span><br />
          <br />
          <Label>Recipient information：</Label>
          <hr />
          <Label>Name:</Label>
          <p>{username}</p>
          <br/>
          <Label>Address:</Label>
          <p>{address}</p>
          <br/>
          <Label>Mobile Phone:</Label>
          <p>{mobile}</p>
          <br/>
        </CardDescription>
        )}
      </CardContent>
      <CardFooter>
      </CardFooter>
    </Card>
  );
}