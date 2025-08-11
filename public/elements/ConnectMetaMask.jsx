import { Button } from '@/components/ui/button';

export default function ConnectMetaMask() {
    function connectMetaMaskAndAuth() {
        window.location.href = 'https://platform.zen7.com/';
    }
    return (
        <Button onClick={connectMetaMaskAndAuth}>Connect Wallet</Button>
    )
}