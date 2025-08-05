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
  const { id, image_url, name, price, id_index, mart_type, wallet_address, mall_account_name } = props;

  const [ txtEmail, setEmail ] = useState('');
  const [ txtPassword, setPassword ] = useState('');
  const [ txtRepassword, setRepassword ] = useState('');

  const [txtName, setName] = useState('');
  const [txtAddress, setAddress] = useState('');
  const [txtMobile, setMobile] = useState('');
  const [isVisible, setVisible] = useState(true);
  const [isConfirm, setConfirm] = useState(false);

  const [selectedValue, setSelectedValue] = useState('');
  const [selectedLabel, setSelectedLabel] = useState('');

  const [ isRegistered, setRegistered ] = useState('');

  const [isAddNew, setAddNew] = useState(false);
  const [isAddNewVisible, setAddNewVisible] = useState(true);
  const [isOpen, setIsOpen] = useState(false);
  // State to hold validation errors
  const [errors, setErrors] = useState({}); // New state for validation errors

  const [addresses, setAddresses] = useState([]);
  const [options, setOptions] = useState([]);

  function handleEmail(e) {
    setEmail(e.target.value);
    setErrors(prev => ({ ...prev, password: '' })); // Clear error when typing
  }

  function handlePassword(e) {
    setPassword(e.target.value);
    setErrors(prev => ({ ...prev, password: '' })); // Clear error when typing
  }

  function handleRepassword(e) {
    setRepassword(e.target.value);
    setErrors(prev => ({ ...prev, repassword: '' })); // Clear error when typing
  }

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
          username: selectedAddressDetails.name,
          address: selectedAddressDetails.desc,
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
          username: selectedAddressDetails.name,
          address: selectedAddressDetails.desc,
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
          username: selectedAddressDetails.name,
          address: selectedAddressDetails.desc,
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
    const check_is_registered = async()=>{
      const res = await axios.get("/mall/user/register", {
        params: {"wallet_address": wallet_address}});
      let is_registered = false;
      if(res.status == 200 && res.data["is_registered"]){
          console.log(`res.data["is_registered"]: ${res.data["is_registered"]}`)
          setRegistered(true);
          is_registered = true;
      }

      if (is_registered) {
        const res = await axios.get("/mall/user/address", 
            {params:{"wallet_address": wallet_address}});
        if (res.status == 200 && res.data) {
          const address_list = res.data;
          setAddresses(address_list);
          setOptions(address_list.map(addr => ({
              label: `${addr.name}`,
              value: addr.id
          })));
          if (address_list.length > 0) {
            setSelectedValue(address_list[0].id);
            setSelectedLabel(address_list[0].name);
          }
        }
      }
    }
    check_is_registered();
  }, []);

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

  const handleRegister = async () => {
    const registerErrors = {};
    if (!txtEmail.trim()) {
      registerErrors.email = "Email is required.";
    }
    regex = /[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$/i;
    if (!regex.test(txtEmail.trim())) {
      registerErrors.email = "Invalid email address.";
    }
    if (!txtPassword.trim()) {
      registerErrors.password = "Password is required.";
    }
    if (txtRepassword.trim() !== txtPassword.trim()) {
      registerErrors.repassword = "Re-password does not match the password.";
    }
    
    if (Object.keys(registerErrors).length > 0) {
      setErrors(registerErrors);
      return;
    }
    setErrors({});

    const newRegister = {
      "wallet_address": wallet_address,
      "email": txtEmail.trim(),
      "password": txtPassword.trim()
    };

    const resp = await axios.post("/mall/user/register", newRegister);
    console.log(`Response register: ${resp.data["status"]}`);
    if (resp.data["status"] === "success") {
      setRegistered(true);
    } else {
      setErrors({"email": resp.data["msg"]});
    }
  }

  const handleSaveAddress = async ()=> {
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
      "wallet_address": wallet_address,
      "address_name": txtName.trim(),
      "address": txtAddress.trim(),
      "mobile": txtMobile.trim()
    };

    const res = await axios.post("/mall/user/address", newAddress)
    console.log(`Response of create user address - id: ${res.data["id"]}, name: ${res.data["name"]}`)

    new_created_address = res.data
    // setAddresses([...addresses, new_created_address]);
    const address_res = await axios.get("/mall/user/address", 
          {params:{"wallet_address": wallet_address}});
    if (address_res.status == 200 && address_res.data) {
      const address_list = address_res.data;
      setAddresses(address_list);
      setOptions(address_list.map(addr => ({
          label: `${addr.name}`,
          value: addr.id
      })));
    }
    setSelectedValue(new_created_address.id);
    setSelectedLabel(new_created_address.name);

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
            mart_type: mart_type,
            payment_type: "usdc",
            status: "finish",
            username: selectedAddressDetails.name,
            address: selectedAddressDetails.desc,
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
    <Card className="ShopConfirmCard">
      <CardHeader className='p-0'>
        <CardTitle className='ShopConfirmCardTit p-3'>Please confirm the purchase information</CardTitle>
      </CardHeader>
      {!isRegistered && (
        <CardContent>
          <CardDescription>
            <>
              <Label className="font-bold">Please register a account first:</Label>&nbsp;&nbsp;
              <hr/>
              <Label htmlFor="txtEmail" className="font-bold">Email:</Label>&nbsp;
              <Input id="txtEmail" value={txtEmail} onChange={handleEmail} required/> {/* Add required attribute */}
              {errors.email && <p className="text-red-500 text-sm mt-1">{errors.email}</p>} {/* Display error */}
              <br/>
              <Label htmlFor="txtPassword" className="font-bold">Password:</Label>&nbsp;
              <Input id="txtPassword" type="password" value={txtPassword} onChange={handlePassword} required /> {/* Add required attribute */}
              {errors.password && <p className="text-red-500 text-sm mt-1">{errors.password}</p>} {/* Display error */}
              <br/>
              <Label htmlFor="txtRepassword" className="font-bold">Re-Password:</Label>&nbsp;
              <Input id="txtRepassword" type="password" value={txtRepassword} onChange={handleRepassword} /> {/* Add required attribute */}
              {errors.repassword && <p className="text-red-500 text-sm mt-1">{errors.repassword}</p>} {/* Display error */}
              <br/>
              <Button variant="link" onClick={handleRegister}>Register</Button>
            </>
          </CardDescription>
        </CardContent>
      )}
      {isRegistered && (
      <>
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
          <>
            <Label className="font-bold">Current login account: {mall_account_name || txtEmail}</Label>
            <br/>
          </>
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
                <Button variant="link" onClick={handleSaveAddress}>Save New Address</Button>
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
                    <p>{selectedAddressDetails.name}</p>
                    <br/>
                    <Label className="font-bold">Address:</Label>&nbsp;
                    <p>{selectedAddressDetails.desc}</p>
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
      </>
    )}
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