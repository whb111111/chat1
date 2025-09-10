import { Card, CardHeader, CardContent, CardTitle, CardFooter } from '@/components/ui/card';
import {
    Carousel,
    CarouselContent,
    CarouselItem,
    CarouselNext,
    CarouselPrevious,
} from '@/components/ui/carousel';
import { Button } from '@/components/ui/button';
import { EmptyDom } from '@/components/EmptyDom';
import { Loading } from '@/components/Loading';

import { useEffect, useState } from 'react';

export default function ShoppingCarousel() {
    const { items, wallet_address } = props;
    const [shopData, setshopData] = useState([])
    const [isLoading, setisLoading] = useState(true)
    // New filter data format: array of single-key objects
    const filterData = Array.isArray(props.props) && props.props[0] && props.props[0].props
        ? props.props[0].props
        : [];

    const handleSelection = (event, id) => {
        console.log(`id: ${id}`)
        if (localStorage.getItem('Mode') !== 'auto') {
            callAction(Object.assign({ "name": "shopping_carousel", "payload": { "id": id } }))
        }
    }
    // Extract tab names from array of single-key objects
    const filterTabs = filterData.map((obj) => Object.keys(obj)[0]).filter(Boolean);
    const [activeTab, setActiveTab] = useState(filterTabs[0] || "")

    const [selectedFilters, setSelectedFilters] = useState(() => {
        const initialFilters = {}
        filterData.forEach((obj) => {
            const key = Object.keys(obj)[0]
            if (key) {
                initialFilters[key] = null
            }
        })
        return initialFilters
    })


    const getCurrentFilterOptions = () => {
        const entry = filterData.find((obj) => Object.prototype.hasOwnProperty.call(obj, activeTab))
        return entry ? entry[activeTab] : []
    }

    const handleFilterSelect = (option) => {
        setSelectedFilters((prev) => {
            const next = {
                ...prev,
                [activeTab]: prev[activeTab] === option ? null : option,
            }
            return next
        })
    }

    // toggle-like
    const getFilterData = async (filterItem) => {
        try {
            setisLoading(true)
            const response = await fetch(`/front/search_products_by_props?prop=${activeTab}&value=${filterItem}`, {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    "Authorization": wallet_address ? wallet_address : '0xb180184D8F46f0a0bAa2FA937f038F9AEF2c3B0D'
                },
            })
            if (response.ok && response.status === 200) {
                const result = await response.json();
                console.log(result, 'resulttt');
                if (result) {
                    const { items } = result
                    setshopData(items)
                    setisLoading(false)
                }

            } else {
                throw new Error('Network response was not ok');
            }

        } catch (error) {
            throw new Error('Network response was not ok');
        }
    }

    useEffect(() => {
        console.log(activeTab, 'activeTab');
        console.log(selectedFilters, 'selectedFilters');
        console.log(selectedFilters[activeTab], 'selectedFilters[activeTab]');

        if (selectedFilters[activeTab]) {
            getFilterData(selectedFilters[activeTab])

        } else {
            setshopData(props.items)
        }
        return () => {

        }
    }, [activeTab, selectedFilters])
    useEffect(() => {
        setshopData(props.items)
        setisLoading(false)
        return () => {

        }
    }, [props])




    return (
        <div>
            {/* Filter Tabs */}
            <div className="flex filterTabContainer">
                {filterTabs.map((tab) => (
                    <div
                        key={tab}
                        onClick={() => setActiveTab(tab)}
                        className={`filterTab ${activeTab === tab ? "activeTab" : ""}`}
                    >
                        {tab}
                    </div>
                ))}
            </div>

            {/* Dynamic Filter Buttons */}
            <div className="flex flex-wrap DynamicFilter">
                {getCurrentFilterOptions().map((option) => (
                    <Button
                        key={`${activeTab}-${option}`}
                        variant={selectedFilters[activeTab] === option ? "filterselect" : "filter"}
                        onClick={() => handleFilterSelect(option)}
                        className={`DynamicFilterItem ${selectedFilters[activeTab] === option ? "activeFilter" : ""}`}
                    >
                        {option}
                    </Button>
                ))}
            </div>
            {
                isLoading ? <Loading></Loading> :    <Carousel opts={{ align: "start" }} className="w-full h-auto max-w-4xl mx-auto">
                <CarouselContent className='CarouselContentDom'>
                    {(Array.isArray(shopData) && shopData.length !== 0) ? shopData.map((item) => (
                        <CarouselItem key={item.id} className="mr-4 CarouselItem basis-1/3 rounded-lg" style={{ marginRight: '1rem', paddingLeft: '0' }} onClick={event => handleSelection(event, item.id)}>
                            <Card className='ShoppingCarouselCard'>
                                <CardContent className="flex ShopCardContent">
                                    <img src={item.image_url} alt={item.name} className=" h-auto object-cover rounded-t-lg" />
                                </CardContent>
                                <CardHeader className='ShopCardHeader'>
                                    <CardTitle className='ShopCardTitle' ><a href="javascript:void(0)" onClick={event => handleSelection(event, item.id)}>{item.name}</a></CardTitle>
                                </CardHeader>
                                <CardFooter className="flex-col items-star p-0">
                                    <p className="ShopPrice pt-2">¥{item.price}</p>
                                </CardFooter>
                            </Card>
                        </CarouselItem>

                    )) : <EmptyDom emptyText='No relevant products were found' logoWidth='w-[40px]'></EmptyDom>
                    }

                </CarouselContent>
                <CarouselPrevious />
                <CarouselNext />
            </Carousel>
            }
         

        </div>

    );
}
