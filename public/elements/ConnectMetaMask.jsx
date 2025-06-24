import { Button } from '@/components/ui/button';

export default function ConnectMetaMask() {
    async function connectMetaMaskAndAuth() {
        if (typeof window.ethereum !== 'undefined') {
            try {
                const accounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
                const address = accounts[0];
                const resp_challenge = await fetch('/auth/challenge')
                if (!resp_challenge.ok) {
                    const errorText = await resp_challenge.text();
                    throw new Error(`Failed to fetch challenge: ${resp_challenge.status} ${errorText}`)
                }
                const data = await resp_challenge.json()
                
                CHALLENGE_MESSAGE_JS = data.challenge_message
                CHALLENGE_ID = data.challenge_id
 
                const signature = await window.ethereum.request({
                    method: 'personal_sign',
                    params: [CHALLENGE_MESSAGE_JS, address],
                });
                
                // Send the data to your FastAPI endpoint
                const response = await fetch('/auth/metamask', { // Assuming your FastAPI app is at root
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        address: address,
                        signature: signature,
                        challenge_id: CHALLENGE_ID,
                        challenge_message: CHALLENGE_MESSAGE_JS // Send the signed challenge
                    }),
                });
                               
                const resp = await response;
                if (resp.ok && resp.status === 200) {
                    // Reload the page to make Chainlit pick up the new headers
                    window.location.href = "/login";
                } else {
                    alert("MetaMask authentication failed: " + resp.message);
                }
            } catch (error) {
                console.error("MetaMask interaction error:", error);
                alert("Failed to connect MetaMask or sign message. See console for details.");
            }
        } else {
            alert("MetaMask is not installed. Please install it to connect.");
        }
    }
    return (
        <Button onClick={connectMetaMaskAndAuth}>Connect MetaMask</Button>
    )
}