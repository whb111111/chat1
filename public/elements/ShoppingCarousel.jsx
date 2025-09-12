import { ShopCard } from '@/components/ShopCard';



export default function ShoppingCarousel() {
    const { items, wallet_address } = props;
    console.log(props, 'props');
    return (
        <ShopCard
            items={items}
            wallet_address={wallet_address}
            props={props.props[0].props}
            callAction={callAction}
        />
    );
}