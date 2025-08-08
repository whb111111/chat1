
import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { useState } from 'react';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label
import { Info,Store } from "lucide-react"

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
            style={{borderRadius:'8px'}}
        />
    </div>
      
    <CardContent className="pt-0 p-0">
        <CardHeader className="p-0 pb-0 ">
            <CardTitle className='ShopMarketTit'>{name}</CardTitle>
            <CardDescription className='ShopMarkDes0'>{description}</CardDescription>
        </CardHeader>
        <hr style={{margin:'16px 0'}} />
        <CardDescription className="m-0">
            <div className="ShopMarktestText" style={{padding:'0'}}>
                <div className="icon"></div>
                <div className="text" style={{display:'flex',alignItems:'center'}}>
                    <Info style={{width:'12px',height:'12px',marginRight:"6px"}}  />
                    
                    This is a sample test product data and is not a real product for sale.</div>
            </div>
            <CardTitle className="ShopMarkDes ">Basic Information</CardTitle>
                <p className="mb-2 ShopMarkShow ">
                    <div className="ShopLabelText w-[86px]" style={{width:'86px'}}>Model</div>
                    <Label className='ShopLabelValueText'>{name}</Label></p>
                <p className="mb-2 ShopMarkShow  ">
                    <div className="ShopLabelText  w-[86px]" style={{width:'86px'}}>Brand</div>
                    <Label className='ShopLabelValueText' >{brand}</Label></p>
                <p className="mb-2 pt-3 ShopMarkShow Merchant ">
                    <div className="ShopLabelText  w-[86px]" style={{width:'86px',display:'flex',alignItems:'center'}}>
                        <Store style={{ width:'16px',height:'16px', marginRight:'2px'}} />
                        Merchant</div>
                    <span className='ShopLabelValueText' >{shop}</span>
                </p>
            <CardFooter className=" ShopMarkFooter p-0"> 
                <p className="">
                    <span className="ShopMarkPrice">{price}</span>
                </p>
                {!isConfirm && (<Button onClick={event => handleConfirm(event, id)} className='buyButton w-[120px] h-[40px]' style={{width:'88px',height:'40px'}}>Buy</Button>)}
            </CardFooter>
        </CardDescription>
        <hr style={{ margin:'16px 0' }} /> 
        <CardDescription className="m-0">
            <CardTitle className="ShopMarkDes ">Detail Information</CardTitle> 
            <div className='ShopMarkDesContent1' >
                {specsArray.map(([key, value])=>
                    <p className="mb-2">
                        <div className="ShopLabelText  w-[144px]" style={{width:'144px'}}>{key}</div>
                        <span className='ShopLabelValueText' >{value}</span>
                    </p>
                )}
            </div>
        </CardDescription>
    </CardContent>
</Card>
  );
}