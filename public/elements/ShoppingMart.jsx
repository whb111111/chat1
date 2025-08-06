
import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { useState } from 'react';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingMart() {
  // Destructure the new props for image and updated description
  const { id, brand, name, price, shop, image_url, specs, description } = props;

  const [isConfirm, setConfirm] = useState(false);

  const handleConfirm = (event, id) => {
    console.log(`ShoppingMart - handleConfirm, id: ${id}`)
    setConfirm(true)
    callAction(Object.assign({"name": "shopping_confirm", "payload": {"target": "confirm", "id": id}}))
  }

  const specsArray = Object.entries(specs);

  return (
    <Card className="ShopMarketCard w-full h-auto max-w-4xl mx-auto  ">
    <div className="w-[320px] mr-5" style={{width:'320px',marginRight:'16px'}} >
        <img
            src={image_url}
            className="w-[320px] h-auto object-cover rounded-t-lg"
        />
    </div>
      
    <CardContent className="pt-0 p-0">
        <CardHeader className="p-0 pb-2 ">
            <CardTitle className='ShopMarketTit'>{name}</CardTitle>
            <CardDescription>{description}</CardDescription>
        </CardHeader>
        <hr className="mb-4" />
        <CardDescription className="mb-6">
            <div className="ShopMarktestText">
                <div className="icon"></div>
                <div className="text">This is a sample test product data and is not a real product for sale.</div>
            </div>
            <CardTitle className="ShopMarkDes mt-2 mb-4">Basic Information:</CardTitle>
                <p className="mb-2 ShopMarkShow ">
                    <div className="ShopLabelText w-[72px]" style={{width:'72px'}}>Model:</div>
                    <Label className='ShopLabelValueText'>{name}</Label></p>
                <p className="mb-2 ShopMarkShow  ">
                    <div className="ShopLabelText  w-[72px]" style={{width:'72px'}}>Brand:</div>
                    <Label className='ShopLabelValueText' >{brand}</Label></p>
                <p className="mb-2 pt-3 ShopMarkShow Merchant ">
                    <div className="ShopLabelText  w-[72px]" style={{width:'72px'}}>Merchant:</div>
                    <span className='ShopLabelValueText' >{shop}</span>
                </p>

            <CardFooter className=" ShopMarkFooter p-0 pt-2 pb-2"> 
                <p className="">
                    <span className="ShopMarkPrice">{price}</span>
                </p>
                {!isConfirm && (<Button onClick={event => handleConfirm(event, id)} className='buyButton w-[120px] h-[40px]' style={{width:'120px',height:'40px'}}>Buy</Button>)}
            </CardFooter>
        </CardDescription>
        <hr className="mb-4" /> 
        <CardDescription className="mb-6">
            <CardTitle className="ShopMarkDes mb-4">Detail Information:</CardTitle> 
            <div className='ShopMarkDesContent1' >
                {specsArray.map(([key, value])=>
                    <p className="mb-2">
                        <div className="ShopLabelText  w-[144px]" style={{width:'144px'}}>{key}:</div>
                        <span className='ShopLabelValueText' >{value}</span>
                    </p>
                )}
                {/* <p className="mb-2">
                    <div className="ShopLabelText  w-[144px]" style={{width:'144px'}}>Screen Size:</div>
                    <span className='ShopLabelValueText' >{screen}</span>
                </p>
                <p className="mb-2">
                    <div className="ShopLabelText  w-[144px]" style={{width:'144px'}}>Memory:</div><span className='ShopLabelValueText' >{memory}</span>
                </p>
                <p className="mb-2">
                    <div className="ShopLabelText  w-[144px]" style={{width:'144px'}}>Storage:</div><span className='ShopLabelValueText' >{storage}</span>
                </p>
                <p className="mb-2">
                    <div className="ShopLabelText  w-[144px]" style={{width:'144px'}}>Weight:</div><span className='ShopLabelValueText' >{weight}</span>
                </p> */}
                {/* <p className="mb-2">
                    <div className="ShopLabelText  w-[144px]">Merchant:</div>
                    <span className='ShopLabelValueText' >{shop}</span>
                </p> */}
            </div>
        </CardDescription>
    </CardContent>
</Card>
  );
}