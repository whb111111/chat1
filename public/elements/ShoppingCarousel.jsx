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
    console.log(props, 'propsss');

    const handleSelection = (event, id) => {
        console.log(`id: ${id}`)
        if (localStorage.getItem('Mode') === 'Auto') {
            callAction(Object.assign({ "name": "shopping_carousel", "payload": { "id": id } }))

        }
    }
    return (
        <Carousel opts={{ align: "start" }} className="w-full h-auto max-w-4xl mx-auto">
            <CarouselContent className='CarouselContentDom'>
                {items.map((item) => ( // Changed key to item.id
                    <CarouselItem key={item.id} className="mr-4 CarouselItem basis-1/3 rounded-lg" style={{ marginRight: '1rem', paddingLeft: '0' }}> {/* Changed basis to 1/3 */}
                        <Card className='ShoppingCarouselCard'>

                            <CardContent className="flex ShopCardContent">
                                <img src={item.image_url} alt={item.name} className=" h-auto object-cover rounded-t-lg" /> {/* Changed w-80 to w-full */}
                            </CardContent>
                            <CardHeader className='ShopCardHeader'>
                                <CardTitle className='ShopCardTitle' ><a href="javascript:void(0)" onClick={event => handleSelection(event, item.id)}>{item.name}</a></CardTitle>
                            </CardHeader>
                            <CardFooter className="flex-col items-star p-0">
                                {/* <p className="ShopDescription  "><a href="javascript:void(0)" onClick={event => handleSelection(event, item.id)}>{item.description}</a></p> */}
                                <p className="ShopPrice pt-2">¥{item.price}</p> {/* Used Tailwind for color */}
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