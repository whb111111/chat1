import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
import { useState, useEffect } from 'react'; // Import React for React.Fragment, etc., and useState/useEffect directly
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import axios from "axios";
import { withPaymentInterceptor, decodeXPaymentResponse } from "x402-axios";
import { createWalletClient, custom, publicActions } from "viem";
import { base } from "viem/chains";

// Make sure you have window.chainlit available for callAction
// This typically comes from Chainlit's runtime environment

// X402MetaMaskClient类
class X402MetaMaskClient {
  walletClient = null;
  httpClient = null;
  address = null;

  async initialize() {
    this.walletClient = await this.createMetaMaskWallet();
    this.address = this.walletClient.account.address;
    const axiosInstance = axios.create({
      baseURL: "https://pay.zen7.com/crypto",
      timeout: 30000,
    });
    this.httpClient = withPaymentInterceptor(axiosInstance, this.walletClient);
  }

  async createMetaMaskWallet() {
    if (!(window).ethereum) {
      throw new Error("请安装 MetaMask 钱包");
    }
    await window.ethereum.request({ method: "eth_requestAccounts" });
    await this.switchToBaseNetwork();
    const baseClient = createWalletClient({
      chain: base,
      transport: custom(window.ethereum),
    }).extend(publicActions);
    const accounts = await baseClient.getAddresses();
    if (!accounts || accounts.length === 0) {
      throw new Error("未找到连接的账户");
    }
    return createWalletClient({
      chain: base,
      transport: custom(window.ethereum),
      account: accounts[0],
    }).extend(publicActions);
  }

  async switchToBaseNetwork() {
    try {
      await window.ethereum.request({
        method: "wallet_switchEthereumChain",
        params: [{ chainId: "0x2105" }], // 8453 主网
      });
    } catch (switchError) {
      if (switchError.code === 4902) {
        await window.ethereum.request({
          method: "wallet_addEthereumChain",
          params: [{
            chainId: "0x2105", // 8453 主网
            chainName: "Base Mainnet",
            nativeCurrency: {
              name: "Ethereum",
              symbol: "ETH",
              decimals: 18,
            },
            rpcUrls: ["https://mainnet.base.org"],
            blockExplorerUrls: ["https://basescan.org"],
          }],
        });
      }
    }
  }
}

export default function ShoppingConfirm() {
  const { id, image_url, name, price, id_index, mart_type } = props;

  const [ txtName, setName ] = useState('');
  const [ txtAddress, setAddress ] = useState('');
  const [ txtMobile, setMobile ] = useState('');
  const [ isVisible, setVisible ] = useState(true);
  const [ isConfirm, setConfirm ] = useState(false);

  const [ selectedValue, setSelectedValue ] = useState('');
  const [ selectedLabel, setSelectedLabel ] = useState('');
  const [ isAddNew, setAddNew ] = useState(false);
  const [ isAddNewVisible, setAddNewVisible ] = useState(true);
  const [isOpen, setIsOpen] = useState(false);
  // State to hold validation errors
  const [errors, setErrors] = useState({}); // New state for validation errors

  const [addresses, setAddresses] = useState([
    {"id": "Seattle", "username": "Todd", "address": "One Microsoft Way, Redmond WA", "mobile": "+1 (800) 642-7676"},
    {"id": "logs_angeles", "username": "George", "address": "2322 Maple Street CA", "mobile": "714-303-9570"},
    {"id": "san_francisco", "username": "Larry", "address": "1179 Duck Creek Road CA", "mobile": "650-900-5696"},
  ]);

  const options = addresses.map(addr => ({
    label: `${addr.username} (${addr.address})`,
    value: addr.id
  }));

  function handleName(e) {
    setName(e.target.value);
    setErrors(prev => ({ ...prev, name: '' })); // Clear error when typing
  }

  function handleAddress(e) {
    setAddress(e.target.value);
    setErrors(prev => ({ ...prev, address: '' })); // Clear error when typing
  }

  function handleMobile(e) {
    setMobile(e.target.value);
    setErrors(prev => ({ ...prev, mobile: '' })); // Clear error when typing
  }

  const handlePayPalCheckout = (event, itemId) => {
    setVisible(false);
    setConfirm(true);
    callAction({
        name: "shopping_checkout",
        payload: {
          id: itemId,
          mart_type: mart_type,
          payment_type: "paypal",
          username: selectedAddressDetails.username,
          address: selectedAddressDetails.address,
          mobile: selectedAddressDetails.mobile
        }
      });
  };

  const handleWeChatCheckout = (event, itemId) => {
    setVisible(false);
    setConfirm(true);
    callAction({
        name: "shopping_checkout",
        payload: {
          id: itemId,
          mart_type: mart_type,
          payment_type: "wechat",
          username: selectedAddressDetails.username,
          address: selectedAddressDetails.address,
          mobile: selectedAddressDetails.mobile
        }
      });
  };

  const handleAliPayCheckout = (event, itemId) => {
    setVisible(false);
    setConfirm(true);
    callAction({
        name: "shopping_checkout",
        payload: {
          id: itemId,
          mart_type: mart_type,
          payment_type: "alipay",
          username: selectedAddressDetails.username,
          address: selectedAddressDetails.address,
          mobile: selectedAddressDetails.mobile
        }
      });
  };


  const handleSelect = (itemValue, itemLabel) => {
    setSelectedValue(itemValue);
    setSelectedLabel(itemLabel);
    setIsOpen(false);
    setAddNew(false);
    setAddNewVisible(true);
    setName('');
    setAddress('');
    setMobile('');
    setErrors({}); // Clear any validation errors
  };

  useEffect(()=>{
    if (options.length > 0 && !selectedValue) {
      setSelectedValue(options[0].value);
      setSelectedLabel(options[0].label);
    }
  }, [options, selectedValue]);

  const handleAddNew = ()=>{
    setAddNew(true);
    setIsOpen(false);
    setAddNewVisible(false);
    setSelectedValue('');
    setSelectedLabel('Add New Address');

    setName('');
    setAddress('');
    setMobile('');
    setErrors({}); // Clear any validation errors when entering add new mode
  };

  const handleSave = ()=> {
    const newErrors = {};
    if (!txtName.trim()) { // .trim() removes leading/trailing whitespace
      newErrors.name = "Name is required.";
    }
    if (!txtAddress.trim()) {
      newErrors.address = "Address is required.";
    }
    if (!txtMobile.trim()) {
      newErrors.mobile = "Mobile Phone is required.";
    }

    if (Object.keys(newErrors).length > 0) {
      setErrors(newErrors); // Set errors to display them
      return; // Stop the save process
    }

    // If validation passes:
    setErrors({}); // Clear any previous errors

    const newAddress = {
      "id": txtAddress.trim() || `new_${Date.now()}`, // Ensure ID is trimmed
      "username": txtName.trim(),
      "address": txtAddress.trim(),
      "mobile": txtMobile.trim()
    };

    setAddresses(prevAddresses => [newAddress, ...prevAddresses]);

    setSelectedValue(newAddress.id);
    setSelectedLabel(`${newAddress.username} (${newAddress.address})`);

    setAddNew(false);
    setAddNewVisible(true);
  };

  const selectedAddressDetails = addresses.find(address => address.id === selectedValue);

  // USDC支付并查询商品信息
  const handleUSDCCheckout = async (event, itemId) => {
    try {
      // 初始化钱包
      const c = new X402MetaMaskClient();
      await c.initialize();
      // 请求购买商品并支付
      const response = await c.httpClient.get("/item"+ id_index);
      console.log(response);
      if (response.status == 200) {
        setVisible(false);
        setConfirm(true);
        callAction({
          name: "shopping_checkout",
          payload: {
            id: itemId,
            mart_type: mart_type,
            payment_type: "usdc",
            status: "finish",
            username: selectedAddressDetails.username,
            address: selectedAddressDetails.address,
            mobile: selectedAddressDetails.mobile
          }
        });
      }
      if (response.headers["x-payment-response"]) {
        const paymentResponse = decodeXPaymentResponse(response.headers["x-payment-response"]);
        console.log(paymentResponse); 
      }
      
    } catch (err) {
      console.error("err:" + err)
      callAction({
          name: "shopping_checkout",
          payload: {
            id: itemId,
            mart_type: mart_type,
            payment_type: "usdc",
            status: "failed",
            err_message: "Transaction canceled."
          }
        });
    }
  };

  return (
    <Card className="w-[300px]">
      <CardHeader>
        <CardTitle>Please confirm the purchase information</CardTitle>
      </CardHeader>
      <CardContent>
        <CardDescription>
           <img
              src={image_url}
              alt={name ? `${name} thumbnail` : "Product thumbnail"}
              className="w-20 h-auto object-cover float-left mr-3 mb-2" // Adjust size and add float/margin
          />
          <div className="float-left overflow-hidden">
            <Label className="font-bold">Product Name:</Label>&nbsp;<span>{name}</span><br />
            <Label className="font-bold">Quantity:</Label>&nbsp;<span>1</span><br />
            <Label className="font-bold">Amount:</Label>&nbsp;<span style={{"color": "red"}}>${price}</span><br />
          </div>
        </CardDescription>
        <CardDescription>
          {!(isAddNew || isConfirm) && (
            <>
              <Label className="font-bold">Choose Recipient address or create one:</Label>&nbsp;&nbsp;
              <DropdownMenu open={isOpen} onOpenChange={setIsOpen}>
                <DropdownMenuTrigger asChild>
                  <Button variant="outline">
                    {selectedLabel || "Pick up an address"}
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent className="w-56 h-auto max-h-60 overflow-y-auto bg-popover opacity-100 shadow-md">
                  <DropdownMenuLabel>Reserved Addresses</DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  {options.length > 0 ? (
                    options.map((option) => (
                      <DropdownMenuItem
                        key={option.value}
                        onSelect={() => handleSelect(option.value, option.label)}
                        className={selectedValue === option.value ? "font-bold bg-accent" : ""}
                      >
                        {option.label}
                      </DropdownMenuItem>
                    ))
                  ) : (
                    <DropdownMenuItem disabled>No addresses available</DropdownMenuItem>
                  )}
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onSelect={handleAddNew}>
                    Add new
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </>
          )}

          {isAddNew && (
            <>
              <hr />
              <Label htmlFor="txtName" className="font-bold">Name:</Label>&nbsp;
              <Input id="txtName" value={txtName} onChange={handleName} required /> {/* Add required attribute */}
              {errors.name && <p className="text-red-500 text-sm mt-1">{errors.name}</p>} {/* Display error */}
              <br/>
              <Label htmlFor="txtAddress" className="font-bold">Address:</Label>&nbsp;
              <Input id="txtAddress" value={txtAddress} onChange={handleAddress} required /> {/* Add required attribute */}
              {errors.address && <p className="text-red-500 text-sm mt-1">{errors.address}</p>} {/* Display error */}
              <br/>
              <Label htmlFor="txtMobile" className="font-bold">Mobile Phone:</Label>&nbsp;
              <Input id="txtMobile" value={txtMobile} onChange={handleMobile} required /> {/* Add required attribute */}
              {errors.mobile && <p className="text-red-500 text-sm mt-1">{errors.mobile}</p>} {/* Display error */}
              <br/>
              <Button variant="link" onClick={handleSave}>Save New Address</Button>
            </>
          )}

          <br />

          {!isAddNew && (
            <>
              <Label className="font-bold">Recipient information:</Label>
              <hr />
              {selectedAddressDetails ? (
                <>
                  <Label className="font-bold">Name:</Label>&nbsp;
                  <p>{selectedAddressDetails.username}</p>
                  <br/>
                  <Label className="font-bold">Address:</Label>&nbsp;
                  <p>{selectedAddressDetails.address}</p>
                  <br/>
                  <Label className="font-bold">Mobile Phone:</Label>&nbsp;
                  <p>{selectedAddressDetails.mobile}</p>
                </>
              ) : (
                <p>No address selected. Please choose one from the dropdown or add a new one.</p>
              )}
            </>
          )}
        </CardDescription>
      </CardContent>
      <CardFooter>
        {isVisible ? (
          <>
          <img src="public/images/paypal-logo.png" className="w-12 h-12 object-cover rounded-md float-left mr-3 mb-2"/>
          <Button variant="link"  onClick={(event) => handlePayPalCheckout(event, id)}>PayPal</Button>
          &nbsp;&nbsp;
          <img src="public/images/usdc-logo.png" className="w-12 h-12 object-cover rounded-md float-left mr-3 mb-2" />
          <Button variant="link" className={isVisible ? "": "hidden"} onClick={(event) => handleUSDCCheckout(event, id)}>USDC</Button>
          &nbsp;&nbsp;
          <img src="public/images/alipay-logo.png" className="w-12 h-12 object-cover rounded-md float-left mr-3 mb-2" />
          <Button variant="link" className={isVisible ? "": "hidden"} onClick={(event) => handleAliPayCheckout(event, id)}>Alipay</Button>
          &nbsp;&nbsp;
          <img src="public/images/wechat-pay-logo.png" className="w-12 h-12 object-cover rounded-md float-left mr-3 mb-2"/>
          <Button variant="link"  onClick={(event) => handleWeChatCheckout(event, id)}>Wechat Pay</Button>
          </>
        ): ""}
      </CardFooter>
    </Card>
  );
}