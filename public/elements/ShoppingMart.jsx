import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { useState } from 'react';
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingMart() {
  // Destructure the new props for image and updated description
  const { mart_type, id, brand, name, price, shop, image_url, os, screen, storage, memory, weight } = props;

  const [ isConfirm, setConfirm ] = useState(false);

  const handleConfirm = (event, id) => {
    console.log(`mart_type: ${mart_type}, id: ${id}`)
    setConfirm(true)
    callAction(Object.assign({"name": "shopping_confirm", "payload": {"target": "confirm", "mart_type": mart_type, "id": id}}))
  }

  return (
    <Card className="w-full h-auto max-w-4xl mx-auto">
            <CardHeader className="pb-3"> {/* Added pb-2 for padding-bottom below title */}
                <CardTitle>{name}</CardTitle>
            </CardHeader>

            <CardContent className="p-6 pt-0"> {/* Adjusted padding-top to remove redundant space */}
                <div className="text-left">
                    <div className="w-80 md:w-1/3 lg:w-1/4 flex-shrink-0 mb-6 md:mb-0 md:mr-6">
                        <img
                            src={image_url}
                            alt={`${brand} ${name}`}
                            className="w-full h-auto object-cover rounded-t-lg"
                        />
                    </div>

                    {/* Basic Information - Added mb-6 for margin-bottom */}
                    <CardDescription className="mb-6">
                        <p className="font-bold mb-2">Basic Information:</p> {/* Added mb-2 below title */}
                        <hr className="mb-4" /> {/* Added mb-4 below hr */}
                        {/* No margin on individual p tags as they naturally stack */}
                        <p className="mb-1"><Label className="font-bold">Model:</Label>&nbsp;<span>{name}</span></p>
                        <p className="mb-1"><Label className="font-bold">Brand:</Label>&nbsp;<span>{brand}</span></p>
                        <p className="mb-1"><Label className="font-bold">Price:</Label>&nbsp;<span className="text-red-500">${price}</span></p>
                    </CardDescription>

                    {/* Detail Information */}
                    <CardDescription>
                        <p className="font-bold mb-2">Detail Information:</p> {/* Added mb-2 below title */}
                        <hr className="mb-4" /> {/* Added mb-4 below hr */}
                        {/* No margin on individual p tags as they naturally stack */}
                        <p className="mb-1"><Label className="font-bold">OS:</Label>&nbsp;<span>{os}</span></p>
                        <p className="mb-1"><Label className="font-bold">Screen Size:</Label>&nbsp;<span>{screen}</span></p>
                        <p className="mb-1"><Label className="font-bold">Memory:</Label>&nbsp;<span>{memory}</span></p>
                        <p className="mb-1"><Label className="font-bold">Storage:</Label>&nbsp;<span>{storage}</span></p>
                        <p className="mb-1"><Label className="font-bold">Weight:</Label>&nbsp;<span>{weight}</span></p>
                        <p className="mb-1"><Label className="font-bold">Merchant:</Label>&nbsp;<span>{shop}</span></p>
                    </CardDescription>
                </div>
            </CardContent>

            <CardFooter className="p-6 pt-0"> {/* Adjusted padding-top to align with CardContent */}
                {!isConfirm && (<Button onClick={event => handleConfirm(event, id)}>Buy</Button>)}
            </CardFooter>
        </Card>
  );
}