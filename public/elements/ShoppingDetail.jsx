import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
// You might need other Shadcn UI components depending on your card design, e.g., Button, Input, Label

export default function ShoppingDetail() {
  // Destructure the new props for image and updated description
  const { image_url, name, os, screen, memory, storage, weight } = props;

  return (
    <Card className="w-[100px]"> {/* Add Tailwind CSS classes for styling */}
      <CardHeader>
        <CardTitle>{name} 的详情信息</CardTitle>
      </CardHeader>
      <CardContent>
        <p><label>操作系统：</label><span>{os}</span></p>
        <p><label>屏幕尺寸：</label><span>{screen}</span></p>
        <p><label>内存：</label><span>{memory}</span></p>
        <p><label>存储：</label><span>{storage}</span></p>
        <p><label>重量：</label><span>{weight}</span></p>
      </CardContent>
      <CardFooter>
      </CardFooter>
    </Card>
  );
}