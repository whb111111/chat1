import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Label } from '@/components/ui/label';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingPayment() {
  // Destructure the new props for image and updated description
  const {payment_type, qr_url, status, err_message, order_id, name, price, username, address, mobile, image_url} = props;
  function resolve_status_response(p_status) {
    title = "Please scan the QR code to complete the payment."
    if (payment_type == "paypal") {
      title = "Please click the buttons to complete the payment."
    }
    switch(p_status) {
      case "init":
        return {"title": title, "response": (
          <div className="flex justify-center">
          {payment_type == "alipay" ? (
            <iframe height="210px" width="210px" src={qr_url} ></iframe>
          ) : payment_type == "wechat" ? (
          <img src={qr_url} alt="QR for payment" className="w-[50px] h-auto mb-4 rounded-md object-cover" />
          ) : payment_type == "paypal" ? (
            <iframe height="110px" width="410px" src={qr_url} ></iframe>
          ) : ""}
          </div>
        )}
      case "finish":
        return {"title": "Payment completed", "response": (
        <>
        {payment_type == "usdc" ? (
          <>
            <p className="font-bold">Payment:&nbsp;<Label>{payment_type}</Label></p>
          </>
        ):(
          <>
            <p className="font-bold">Order No.:&nbsp;<Label>{order_id}</Label></p>
            <p className="font-bold">Payment:&nbsp;<Label>{payment_type}</Label></p>
          </>)}
        </>)};
      case "canceled":
        return {"title": "Payment canceled", "response": (<p className="font-bold">Operation timed out, transaction canceled.</p>)};
      case "failed":
        return {"title": "Payment failed", "response": (<p className="font-bold">{err_message || "Unknown error, transaction failed." }</p>)};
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
          <img
              src={image_url}
              alt={name ? `${name} thumbnail` : "Product thumbnail"}
              className="w-20 h-auto object-cover float-left mr-3 mb-2" // Adjust size and add float/margin
          />
          <Label className="font-bold">Product Name:</Label>&nbsp;<span>{name}</span><br />
          <Label className="font-bold">Quantity:</Label>&nbsp;<span>1</span><br />
          <Label className="font-bold">Amount:</Label>&nbsp;<span style={{"color": "red"}}>${price}</span><br />
          <br />
          <Label className="font-bold">Recipient information:</Label>
          <hr />
          <Label className="font-bold">Name:</Label>&nbsp;
          <p>{username}</p>
          <br/>
          <Label className="font-bold">Address:</Label>&nbsp;
          <p>{address}</p>
          <br/>
          <Label className="font-bold">Mobile Phone:</Label>&nbsp;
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