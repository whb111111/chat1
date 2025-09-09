import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Label } from '@/components/ui/label';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingPayment() {
  // Destructure the new props for image and updated description
  const { payment_type, qr_url, status, err_message, order_id, name, price, username, address, mobile, image_url } = props;
  const truncateNumber = (number) => {
    if (!number) return '--'
    return `${number.slice(0, 3)}***${number.slice(-4)}`
  }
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
                <div style={{ paddingTop: '20px' }} >
                  <iframe height="210px" width="210px" src={qr_url} ></iframe>
                </div>

              ) : payment_type == "wechat" ? (
                <div className="pt-[20px]" style={{ paddingTop: '20px' }}>
                  <img src={qr_url} alt="QR for payment" className="h-auto rounded-md object-cover" style={{ width: '160px', height: '160px' }} />
                </div>
              ) : payment_type == "paypal" ? (
                <div style={{ paddingTop: '20px' }} >
                  <iframe height="80px" width="410px" src={qr_url} ></iframe>
                </div>
              ) : ""}
            </div>
          )
        }
      case "finish":
        return {
          "title": "Payment completed", "response": (
            <>
              <div className="finishShowDom pb-3">
                <img src="public/images/success.png" alt="" className="" />
                <div className='paySuccessText'>Payment successful !</div>
              </div>
              {payment_type == "usdc" ? (
                <>
                 <div className='ShopMarkDesContent pb-3'>
                    <p className="mb-1">
                      <div className="ShopLabelText">Order No</div>
                      <Label className='ShopLabelValueText'>{order_id}</Label></p>
                    <p className="mb-1">
                      <div className="ShopLabelText">Payment</div>
                      <Label className='ShopLabelValueText1' >{payment_type}</Label></p>
                  </div>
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
            </>


          )
        };
      case "canceled":
        return { "title": "Payment canceled", "response": (<p className="" style={{ paddingTop: '20px' }}>Operation timed out, transaction canceled.</p>) };
      case "failed":
        return { "title": "Payment failed", "response": (<p className="font-bold" style={{ paddingTop: '20px' }}>{err_message || "Unknown error, transaction failed."}</p>) };
      default:
        return { title: "Unknown status", response: (<p style={{ paddingTop: '20px' }}>Unknown payment status.</p>) };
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
            <hr style={{ margin: '20px 0' }} />

            <div className=" flex items-center  ">
              <img
                src={image_url}
                alt={name}
                width={80}
                style={{ margin: '0 24px 20px 0' }}
                className=" object-cover"
              />
              <div className="goodsDetail flex flex-col">
                <div> {name || '--'}</div>
              </div>
              <div className="flex flex-col items-end goodsDetailInfo">
                <span className="text-lg font-semibold">{price || '--'}</span>
                <span className="text-sm text-gray-500">×1</span>
              </div>

            </div>
            <hr />
            <CardDescription className='p-0'>
              <Label className="ShopLabelValueText" style={{ padding: '20px 0', display: 'inline-block' }}>Recipient information:</Label>
              <div style={{ padding: '16px 0 20px 0' }}>
                <div className="shopRecipientDom">
                  <div className="userDom">
                    <span>{username}</span>
                    <span>{truncateNumber(mobile)}</span>
                  </div>
                  <div className="addressDom">
                    {address}
                  </div>
                </div>
              </div>
              {/* <div className="ShopMarkTopInfo">
                <div className='' style={{ marginRight: '16px' }}>
                  <div className="ShopConfirmLabelText ">Name:</div>
                  <div className="ShopMarkValueShow ">{username}</div>
                </div>

                <div>
                  <div className="ShopConfirmLabelText ">Mobile Phone:</div>
                  <div className="ShopMarkValueShow ">{mobile}</div>

                </div>
              </div>
              <div className="ShopMarkBottomInfo " style={{ paddingTop: '20px' }}>
                <div className="ShopConfirmLabelText ">Address:</div>
                <div className="ShopMarkValueShow ">{address}</div>
              </div> */}
            </CardDescription>
          </CardDescription>
        )}
      </CardContent>
    </Card>
  );
}