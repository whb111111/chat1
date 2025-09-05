import { Card, CardHeader, CardContent, CardTitle, CardFooter } from '@/components/ui/card';
import {
    Carousel,
    CarouselContent,
    CarouselItem,
    CarouselNext,
    CarouselPrevious,
} from '@/components/ui/carousel';
import { Button } from '@/components/ui/button';
import { useState } from 'react';

export default function ShoppingCarousel() {
    const { mart_type, items } = props;
    console.log(props, 'propsss');
    const filterData = {
        "Storage Capacity": ["Up to 3.9 GB", "16 GB", "32 GB", "64 GB", "128 GB", "256 GB", "512 GB & above"],
        Weight: [1, 2, 3, 4, 5],
        "Resolution Ratio": ["720p", "1080p", "1440p", "4K", "8K"],
        Price: ["Under ¥300", "¥300-¥500", "¥500-¥800", "¥800-¥1200", "Above ¥1200"],
        Merchant: ["Official Store", "Authorized Dealer", "Third Party", "Refurbished"],
    }
    const handleSelection = (event, id) => {
        console.log(`id: ${id}`)
        if (localStorage.getItem('Mode') === 'Auto') {
            callAction(Object.assign({ "name": "shopping_carousel", "payload": { "id": id } }))

        }
    }
    const filterTabs = Object.keys(filterData)
    const [activeTab, setActiveTab] = useState(filterTabs[0] || "")

    const [selectedFilters, setSelectedFilters] = useState(() => {
        const initialFilters = {}
        Object.entries(filterData).forEach(([key, options]) => {
            if (options.length > 0) {
                initialFilters[key] = options[0]
            }
        })
        return initialFilters
    })


    const getCurrentFilterOptions = () => {
        return filterData[activeTab] || []
    }

    const handleFilterSelect = (option) => {
        setSelectedFilters((prev) => ({
            ...prev,
            [activeTab]: option,
        }))
    }

    const formatOptionDisplay = (option, category) => {
        if (typeof option === "number") {
            switch (category) {
                case "Weight":
                    return `${option}kg`
                case "Price":
                    return `¥${option}`
                default:
                    return option.toString()
            }
        }
        return option
    }

    return (
        <div>
            {/* Filter Tabs */}
            <div className="flex filterTabContainer">
                {filterTabs.map((tab) => (
                    <div
                        key={tab}
                        onClick={() => setActiveTab(tab)}
                        className={`
                             "filterTab",
                           ${activeTab === tab ? "activeTab" : ""}
                        `}
                    >
                        {tab}
                    </div>
                ))}
            </div>

            {/* Dynamic Filter Buttons */}
            <div className="flex flex-wrap DynamicFilter">
                {getCurrentFilterOptions().map((option) => (
                    <Button
                        key={option}
                        variant={selectedFilters[activeTab] === option ? "filterselect" : "filter"}
                        size="sm"
                        onClick={() => handleFilterSelect(option)}
                        className={`"DynamicFilterItem",
                            ${selectedFilters[activeTab] === option
                                ? "activeFilter"
                                : ""}`}
                    >
                        {formatOptionDisplay(option, activeTab)}
                    </Button>
                ))}
            </div>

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

        </div>

    );
}