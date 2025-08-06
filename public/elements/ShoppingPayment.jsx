import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Label } from '@/components/ui/label';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingPayment() {
  // Destructure the new props for image and updated description
  const { payment_type, qr_url, status, err_message, order_id, name, price, username, address, mobile, image_url } = props;
  function resolve_status_response(p_status) {
    title = "Please scan the QR code to complete the payment."
    if (payment_type == "paypal") {
      title = "Please click the buttons to complete the payment."
    }
    switch (p_status) {
      case "init":
        return {
          "title": title, "response": (
            <div className="flex justify-center">
              {payment_type == "alipay" ? (
                <iframe height="210px" width="210px" src={qr_url} ></iframe>
              ) : payment_type == "wechat" ? (
                <img src={qr_url} alt="QR for payment" className="w-[146px] h-auto mb-4 rounded-md object-cover" />
              ) : payment_type == "paypal" ? (
                <iframe height="110px" width="410px" src={qr_url} ></iframe>
              ) : ""}
            </div>
          )
        }
      case "finish":
        return {
          "title": "Payment completed", "response": (
            <>
              <div className="finishShowDom pb-3">
                <img src="public/images/success.png" alt="" className="w-[40px] pt-6 pb-4" />
                <div className='paySuccessText'>Payment successful !</div>
              </div>
              {payment_type == "usdc" ? (
                <>
                  <p className="font-bold">Payment:&nbsp;<Label>{payment_type}</Label></p>
                </>
              ) : (
                <>
                  <div className='ShopMarkDesContent pb-3'>
                    <p className="mb-1">
                      <div className="ShopLabelText">Order No</div>
                      <Label className='ShopLabelValueText'>{order_id}</Label></p>
                    <p className="mb-1">
                      <div className="ShopLabelText">Payment</div>
                      <Label className='ShopLabelValueText' >{payment_type}</Label></p>
                  </div>

                </>

              )}
            </>)
        };
      case "canceled":
        return { "title": "Payment canceled", "response": (<p className="">Operation timed out, transaction canceled.</p>) };
      case "failed":
        return { "title": "Payment failed", "response": (<p className="font-bold">{err_message || "Unknown error, transaction failed."}</p>) };
    }
  }
  current_response = resolve_status_response(status);

  return (
    <Card className="" style={{ border: 'none', boxShadow: 'none' }} > {/* Add Tailwind CSS classes for styling */}
      <CardHeader className='p-0'>
        <CardTitle className='p-3 ShopConfirmCardTit'>
          {current_response.title}
        </CardTitle>
      </CardHeader>
      <CardContent className='p-0 pt-6'>
        {current_response.response}


        {status == "finish" && (
          <CardDescription className='pt-3'>
            <hr />
            <div className="shopConfirmShow">
              <CardDescription className='pt-3'>
                <img
                  alt={name}
                  src={image_url}
                  className="h-auto object-cover " // Adjust size and add float/margin
                  style={{ margin: '0.75rem 1rem 0.75rem 0', width: '124px' }}
                />
              </CardDescription>
              <CardDescription>
                <div className=" ShopConfirmInfos ">
                  <div>  <Label className="ShopLabelText">Product Name:</Label><span className='ShopLabelValueText'>{name}</span> </div>
                  <div>
                    <Label className="ShopLabelText">Quantity:</Label><span className='ShopLabelValueText'>1</span>
                  </div>
                  <div>
                    <Label className="ShopLabelText">Amount:</Label><span className='ShopLabelValueText' style={{ "color": "var(--shopPrice)" }}>{price}</span>
                  </div>
                </div>
              </CardDescription>
            </div>
            {/* <img
              src={image_url}
              alt={name}
              style={{ width: '124px' }}
              className="w-[124px] h-auto object-cover  mb-2 mt-6" // Adjust size and add float/margin
            />
            <CardDescription>
              <div className=" ShopConfirmInfo overflow-hidden">
                <div>  <Label className="ShopLabelText">Product Name:</Label><br /><span className='ShopLabelValueText'>{name}</span> </div>
                <div>
                  <Label className="ShopLabelText">Quantity:</Label><br /><span className='ShopLabelValueText'>1</span>
                </div>
                <div>
                  <Label className="ShopLabelText">Amount:</Label><br /><span className='ShopLabelValueText' style={{ "color": "var(--shopPrice)" }}>{price}</span>
                </div>
              </div>
            </CardDescription> */}
            <hr />
            <CardDescription className='pt-6'>
              <Label className="ShopLabelValueText">Recipient information:</Label>
              <div className="ShopMarkTopInfo pt-4">
                <div className='mr-3'>
                  <div className="ShopConfirmLabelText pb-2">Name:</div>
                  <div className="ShopMarkValueShow pl-3">{username}</div>
                </div>

                <div>
                  <div className="ShopConfirmLabelText pb-2">Mobile Phone:</div>
                  <div className="ShopMarkValueShow pl-3">{mobile}</div>

                </div>
              </div>
              <div className="ShopMarkBottomInfo pt-3 ">
                <div className="ShopConfirmLabelText pb-2">Address:</div>
                <div className="ShopMarkValueShow pl-3">{address}</div>
              </div>
            </CardDescription>
          </CardDescription>
        )}
      </CardContent>
      <CardFooter>
      </CardFooter>
    </Card>
  );
}