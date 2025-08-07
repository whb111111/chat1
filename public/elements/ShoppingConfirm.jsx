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
  const { id, image_url, name, price, id_index } = props;

  const [txtName, setName] = useState('');
  const [txtAddress, setAddress] = useState('');
  const [txtMobile, setMobile] = useState('');
  const [isVisible, setVisible] = useState(true);
  const [isConfirm, setConfirm] = useState(false);

  const [selectedValue, setSelectedValue] = useState('');
  const [selectedLabel, setSelectedLabel] = useState('');
  const [isAddNew, setAddNew] = useState(false);
  const [isAddNewVisible, setAddNewVisible] = useState(true);
  const [isOpen, setIsOpen] = useState(false);
  // State to hold validation errors
  const [errors, setErrors] = useState({}); // New state for validation errors

  const [addresses, setAddresses] = useState([
    { "id": "Seattle", "username": "Todd", "address": "One Microsoft Way, Redmond WA", "mobile": "+1 (800) 642-7676" },
    { "id": "logs_angeles", "username": "George", "address": "2322 Maple Street CA", "mobile": "714-303-9570" },
    { "id": "san_francisco", "username": "Larry", "address": "1179 Duck Creek Road CA", "mobile": "650-900-5696" },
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

  useEffect(() => {
    if (options.length > 0 && !selectedValue) {
      setSelectedValue(options[0].value);
      setSelectedLabel(options[0].label);
    }
  }, [options, selectedValue]);

  const handleAddNew = () => {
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

  const handleSave = () => {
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
      const response = await c.httpClient.get("/item" + id_index);
      console.log(response);
      if (response.status == 200) {
        setVisible(false);
        setConfirm(true);
        callAction({
          name: "shopping_checkout",
          payload: {
            id: itemId,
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
          payment_type: "usdc",
          status: "failed",
          err_message: "Transaction canceled."
        }
      });
    }
  };

  return (
    <Card className="ShopConfirmCard">
      <CardHeader className='p-0'>
        <CardTitle className='ShopConfirmCardTit p-3'>Please confirm the purchase information</CardTitle>
      </CardHeader>
      <CardContent  className='p-0 pt-3'>
        <div className="shopConfirmShow">
        <CardDescription className='pt-3'>
          <img
            src={image_url}
            className="w-20 h-auto object-cover " // Adjust size and add float/margin
            style={{margin:'0.75rem 1rem 0.75rem 0'}}
          />
        </CardDescription>
        <CardDescription>
          <div className=" ShopConfirmInfos ">
            <div>  <Label className="ShopLabelText">Product Name:</Label><span className='ShopLabelValueText'>{name}</span> </div>
            <div>
              <Label className="ShopLabelText">Quantity:</Label><span className='ShopLabelValueText'>1</span>
            </div>
            <div>
              <Label className="ShopLabelText">Amount:</Label><span className='ShopLabelValueText' style={{ "color": "var(--shopPrice)" }}>{price}</span>
            </div>
          </div>
        </CardDescription>
        </div>
        
        <hr />
        <CardDescription className='pb-3 pt-3'>
          {!(isAddNew || isConfirm) && (
            <div style={{ padding: '0.75rem 0 0 0' }}>
              <Label className="font-bold">Choose Recipient address or create one:</Label>
              &nbsp;&nbsp;
              <DropdownMenu open={isOpen} onOpenChange={setIsOpen}>
                <DropdownMenuTrigger asChild>
                  <Button variant="outline" className='ShopMarkSelectLabel px-2 py-1' >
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
            </div>
          )}

          {isAddNew && (
            <>
              <div style={{ padding: '0.75rem 0' }}>
                <div className="ShopMarkTopInfo">
                  <div className="mr-3" style={{marginRight:'16px'}}>
                    <Label htmlFor="txtName" className="ShopConfirmLabelText">Name:</Label>&nbsp;
                    <Input id="txtName" className={{  }}  style={{marginTop:'0.75rem'}} value={txtName} onChange={handleName} required /> {/* Add required attribute */}
                    {errors.name && <p className="text-red-500 text-sm mt-1">{errors.name}</p>} {/* Display error */}
                  </div>

                  <div>
                    <Label htmlFor="txtMobile" className="ShopConfirmLabelText">Mobile Phone:</Label>&nbsp;
                    <Input id="txtMobile" style={{marginTop:'0.75rem'}} value={txtMobile} onChange={handleMobile} required /> {/* Add required attribute */}
                    {errors.mobile && <p className="text-red-500 text-sm mt-1">{errors.mobile}</p>} {/* Display error */}

                  </div>
                </div>
                <div className="ShopMarkBottomInfo pt-3 ">
                  <Label htmlFor="txtAddress" className="ShopConfirmLabelText">Address:</Label>&nbsp;
                  <Input id="txtAddress" style={{marginTop:'0.75rem'}} value={txtAddress} onChange={handleAddress} required /> {/* Add required attribute */}
                  {errors.address && <p className="text-red-500 text-sm mt-1">{errors.address}</p>} {/* Display error */}
                </div>
              </div>

              <Button variant="link" onClick={handleSave}>Save New Address</Button>
            </>
          )}

          <br />

          {!isAddNew && (
            <>
              <Label className="ShopLabelValueText   " style={{ padding: '1rem 0 0 0' }} >Recipient information:</Label>
              {selectedAddressDetails ? (
                <div style={{ padding: '0.75rem 0 1rem 0' }}>
                  <div className="ShopMarkTopInfo">
                    <div className="mr-3" style={{ marginRight: '1rem' }}>
                      <div className="ShopConfirmLabelText pb-2">Name:</div>
                      <div className="ShopMarkValueShow pl-3">{selectedAddressDetails.username}</div>
                    </div>

                    <div>
                      <div className="ShopConfirmLabelText pb-2">Mobile Phone:</div>
                      <div className="ShopMarkValueShow pl-3">{selectedAddressDetails.mobile}</div>

                    </div>
                  </div>
                  <div className="ShopMarkBottomInfo pt-3 ">
                    <div className="ShopConfirmLabelText pb-2">Address:</div>
                    <div className="ShopMarkValueShow pl-3">{selectedAddressDetails.address}</div>
                  </div>
                </div>
              ) : (
                <p>No address selected. Please choose one from the dropdown or add a new one.</p>
              )}
            </>
          )}
        </CardDescription>

      </CardContent>
      <hr />
      <div className="ShopLabelValueText" style={{ padding:'0.75rem 0' }}>Payment Method</div>

      <CardFooter className=' ShopConfirmFooterDom p-0 pt-2 pb-2'>
        {isVisible ? (
          <>
           
            <div className=" clickButton payPalButton" onClick={(event) => handlePayPalCheckout(event, id)}>
              <img src="public/images/paypal-logo.png" className="mr-1 " />
              PayPal
            </div>
            <div className="clickButton usdcPayButton" onClick={(event) => handleUSDCCheckout(event, id)}>
              <img src="public/images/usdc-logo.png" className="mr-1 " />
              USDC
            </div>
            <div className="  clickButton wechatPayButton" onClick={(event) => handleWeChatCheckout(event, id)}>
              <img src="public/images/wechat-pay-logo.png" className="mr-1" />
              Wechat Pay
            </div>
            <div className="  clickButton aliPayButton" onClick={(event) => handleAliPayCheckout(event, id)}>
              <img src="public/images/alipay-logo.png" className="mr-1 " />
              Alipay
            </div>
          </>
        ) : ""}

      </CardFooter>
      <div className="ShopMarktestText">
        <div className="icon"></div>
        <div className="text">Important: You are about to make a test payment! You will pay the actual amount but will not receive the goods.</div>
      </div>
    </Card>
  );
}
