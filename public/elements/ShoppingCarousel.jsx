import { Card, CardHeader, CardContent, CardTitle, CardFooter } from '@/components/ui/card';
import { 
  Carousel,
  CarouselContent,
  CarouselItem,
  CarouselNext,
  CarouselPrevious,
} from '@/components/ui/carousel';
import { Button } from '@/components/ui/button';

export default function ShoppingCarousel() {
    const { mart_type, items } = props;
    const handleSelection = (event, id) => {
        console.log(`mart_type: ${mart_type}, id: ${id}`)
        callAction(Object.assign({"name": "shopping_carousel", "payload": {"mart_type": mart_type, "id": id}}))
    }
    return (
        <Carousel opts={{align: "start"}} className="w-full h-auto max-w-4xl mx-auto">
            <CarouselContent>
            {items.map((item) => ( // Changed key to item.id
            <CarouselItem key={item.id} className="pl-4 basis-1/3"> {/* Changed basis to 1/3 */}
                <Card>
                <CardHeader>
                    <CardTitle>{item.name}</CardTitle>
                </CardHeader>
                <CardContent className="flex p-6">
                    <img src={item.image_url} alt={item.name} className="w-20 h-auto object-cover rounded-t-lg" /> {/* Changed w-80 to w-full */}
                </CardContent>
                <CardFooter className="flex-col items-start p-6 pt-0">
                    <p className="text-sm mb-2 text-blue-500"><a href="javascript:void(0)" onClick={event => handleSelection(event, item.id)}>{item.description}</a></p>
                    <p className="text-md mb-2 text-red-500">${item.price}</p> {/* Used Tailwind for color */}
                </CardFooter>
                </Card>
            </CarouselItem>
            ))}
            </CarouselContent>
            <CarouselPrevious />
            <CarouselNext />
        </Carousel>
    );
}