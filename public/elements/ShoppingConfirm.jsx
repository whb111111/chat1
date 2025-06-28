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
        <CardTitle>确认购买信息</CardTitle>
      </CardHeader>
      <CardContent>
        <CardDescription>
        <Label>商品名称:</Label><span>{name}</span><br />
        <Label>数量:</Label><span>1</span><br />
        <Label>金额:</Label><span style={{"color": "red"}}>￥{price}</span><br />
        </CardDescription>
        <br />
        <br />
        <CardDescription>
        <Label>收件人信息：</Label>
        <hr />
        <Label>姓名:</Label>
        <Input id="txtName" value={txtName} onChange={handleName} />
        <br/>
        <Label>地址:</Label>
        <Input id="txtAddress" value={txtAddress} onChange={handleAddress} />
        <br/>
        <Label>联系电话:</Label>
        <Input id="txtMobile" value={txtMobile} onChange={handleMobile} />
        <br/>
        </CardDescription>
        <Button className={isVisible ? "": "hidden"} onClick={event=>handleCheckout(event, id)}>确认支付</Button>
      </CardContent>
      <CardFooter>
      </CardFooter>
    </Card>
  );
}