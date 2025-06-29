import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
import { useState } from 'react'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingConfirm() {
  // Destructure the new props for image and updated description
  const { id, name, price } = props;
  const [ txtName, setName ] = useState('');
  const [ txtAddress, setAddresss ] = useState('');
  const [ txtMobile, setMobile ] = useState('');
  const [ isVisible, setVisible ] = useState(true);

  function handleName(e) {
    setName(e.target.value);
  }

  function handleAddress(e) {
    setAddresss(e.target.value);
  }

  function handleMobile(e) {
    setMobile(e.target.value);
  }

  const handleCheckout = (event, id) => {
    setVisible(false);
    callAction(Object.assign({"name": "shopping_checkout", "payload": {"id": id, "username": txtName, "address": txtAddress, "mobile": txtMobile}}))
  }

  return (
    <Card className="w-[300px]"> {/* Add Tailwind CSS classes for styling */}
      <CardHeader>
        <CardTitle>Please confirm the purchase information</CardTitle>
      </CardHeader>
      <CardContent>
        <CardDescription>
        <Label>Product Name:</Label><span>{name}</span><br />
        <Label>Quantity:</Label><span>1</span><br />
        <Label>Amount:</Label><span style={{"color": "red"}}>${price}</span><br />
        </CardDescription>
        <br />
        <br />
        <CardDescription>
        <Label>Recipient information：</Label>
        <hr />
        <Label>Name:</Label>
        <Input id="txtName" value={txtName} onChange={handleName} />
        <br/>
        <Label>Address:</Label>
        <Input id="txtAddress" value={txtAddress} onChange={handleAddress} />
        <br/>
        <Label>Mobile Phone:</Label>
        <Input id="txtMobile" value={txtMobile} onChange={handleMobile} />
        <br/>
        </CardDescription>
        <Button className={isVisible ? "": "hidden"} onClick={event=>handleCheckout(event, id)}>Confirm payment</Button>
      </CardContent>
      <CardFooter>
      </CardFooter>
    </Card>
  );
}