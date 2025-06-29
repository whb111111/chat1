import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingPayment() {
  // Destructure the new props for image and updated description
  const { qr_url, status, order_id } = props;
  function resolve_status_response(p_status) {
    switch(p_status) {
      case "init":
        return {"title": "Please scan the QR code to complete the payment.", "response": (<img src={qr_url} alt="QR for payment" className="w-full h-auto mb-4 rounded-md object-cover" />)}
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
      </CardContent>
      <CardFooter>
      </CardFooter>
    </Card>
  );
}