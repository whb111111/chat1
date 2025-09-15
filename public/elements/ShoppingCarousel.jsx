import { ShopCard } from '@/components/ShopCard';



export default function ShoppingCarousel() {
    const { items, wallet_address } = props;
    console.log(props, 'props');
    const propsParams = (props.props && props.props[0] && props.props[0].props )? props.props[0].props : {}
    return (
        <ShopCard
            items={items}
            wallet_address={wallet_address}
            props={propsParams}
            callAction={callAction}
        />
    );
}