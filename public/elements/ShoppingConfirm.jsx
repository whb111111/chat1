import React from 'react';
import { Card, CardHeader, CardTitle, CardContent, CardDescription, CardFooter } from "@/components/ui/card";
import { Button } from '@/components/ui/button';
import { useState, useEffect } from 'react'; // Import React for React.Fragment, etc., and useState/useEffect directly
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { ChevronDown, ChevronUp, Plus, Info, } from "lucide-react"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
  DropdownMenuGroup
} from "@/components/ui/dropdown-menu";
import { Loading } from '@/components/Loading';
import axios from "axios";
import { withPaymentInterceptor, decodeXPaymentResponse } from "x402-axios";
import { createWalletClient, custom, publicActions } from "viem";
import { base } from "viem/chains";
import { channel } from "diagnostics_channel";
import { ChatIntegrationNative } from '@/components/AddressSelector';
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
  const { id, image_url, name, price, id_index, wallet_address, mall_account_name, sku_id, shopId } = props;

  const [selectAddress, setselectAddress] = useState()
  const [currentView, setCurrentView] = useState('main');
  useEffect(() => {
    console.log(currentView, 'currentViewcurrentViewcurrentView');


    return () => {

    }
  }, [currentView])


  const [showLoading, setshowLoading] = useState(true)
  const [txtEmail, setEmail] = useState('');
  const [txtPassword, setPassword] = useState('');
  const [txtRepassword, setRepassword] = useState('');

  const [txtName, setName] = useState('');
  const [txtAddress, setAddress] = useState('');
  const [txtMobile, setMobile] = useState('');
  const [isVisible, setVisible] = useState(true);
  const [isConfirm, setConfirm] = useState(false);

  const [selectedValue, setSelectedValue] = useState('');
  const [selectedLabel, setSelectedLabel] = useState('');

  const [isRegistered, setRegistered] = useState('');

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
        chosen_product: {
          spuId: itemId,
          sku_id: sku_id,
          shop_id: shopId,
        },
        chosen_address: selectAddress,
        token: localStorage.getItem('TOKEN'),
        payment_type: "paypal"
      }
    });
  };

  const handleWeChatCheckout = (event, itemId) => {
    setVisible(false);
    setConfirm(true);
    callAction({
      name: "shopping_checkout",
      payload: {
        chosen_product: {
          spuId: itemId,
          sku_id: sku_id,
          shop_id: shopId,
        },
        chosen_address: selectAddress,
        token: localStorage.getItem('TOKEN'),
        payment_type: "wechat"
      }
    });
  };

  const handleAliPayCheckout = (event, itemId) => {
    setVisible(false);
    setConfirm(true);
    callAction({
      name: "shopping_checkout",
      payload: {
        chosen_product: {
          spuId: itemId,
          sku_id: sku_id,
          shop_id: shopId,
        },
        chosen_address: selectAddress,
        payment_type: "alipay",
        token: localStorage.getItem('TOKEN')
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

  const BASE_MALL_URL = "https://avatar.sr007.com"

  useEffect(() => {
    const check_is_registered = async () => {
      const res = await axios.post(
        BASE_MALL_URL + "/mall4cloud_user/ua/user/get_info_wallet_address",
        { "walletAddress": wallet_address }, // 第二个参数：请求体数据
        { // 第三个参数：配置对象（包含headers）
          headers: {
            "Content-Type": "application/json"
          }
        }
      );
      let is_registered = false;
      if (res.data['success'] == true && res.data.data['userId']) {//res.data["is_registered"]
        setRegistered(true);
        is_registered = true;
        const mall_account_session = res.data.data['token']
        if (mall_account_session) {
          const token = mall_account_session
          if (token) {
            localStorage.setItem('TOKEN', token)
          }

        }


      }
      setTimeout(() => {
        setshowLoading(false)
      }, 100);
      if (is_registered) {
        const res = await axios.post(BASE_MALL_URL + "/mall4cloud_user/ua/user/useraddrlist",
          { "walletAddress": wallet_address }, // 第二个参数：请求体数据
          { // 第三个参数：配置对象（包含headers）
            headers: {
              "Authorization": localStorage.getItem('TOKEN'),
              "Content-Type": "application/json"
            }
          }
        );

        if (res.data['success'] == true && res.data) {
          const address_list = res.data.data;
          setAddresses(address_list);
          setAddNewVisible(true);

          setOptions(address_list.map(addr => ({
            label: `${addr.addr}`,
            value: addr.addrId
          })));
          if (address_list.length > 0) {

            setSelectedValue(address_list[0].addrId);
            setSelectedLabel(address_list[0].addr);
            setVisible(true)
          } else {
            setVisible(false)
          }
        }
      }
    }
    check_is_registered();
  }, [isRegistered]);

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
    //if (!regex.test(txtEmail.trim())) {
    //  registerErrors.email = "Invalid email address.";
    //}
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
      "walletAddress": wallet_address,
      "nickName": txtEmail.trim(),
      "userName": txtEmail.trim(),
      "password": txtPassword.trim()
    };
    const resp = await axios.post(BASE_MALL_URL + "/mall4cloud_user/ua/user/chatregister",
      newRegister, // 第二个参数：请求体数据
      { // 第三个参数：配置对象（包含headers）
        headers: {
          "Content-Type": "application/json"
        }
      }
    );

    if (resp.data["success"] === true) {
      setRegistered(true);
      const token = resp.data.data["accessToken"]
      localStorage.setItem('TOKEN', token)

      const resplogin = await axios.post(BASE_MALL_URL + "/mall4cloud_auth/ua/login_chat",
        { "principal": newRegister.userName, "credentials": newRegister.password, "sysType": 0 }, // 第二个参数：请求体数据
        { // 第三个参数：配置对象（包含headers）
          headers: {
            "Content-Type": "application/json"
          }
        }
      );
      console.log(`resploginResponse register: ${JSON.stringify(resplogin)}`);

    } else {
      setErrors({ "email": resp["msg"] });
    }
  }

  const handleSave = async () => {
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
      "walletAddress": wallet_address,
      "consignee": txtName.trim(),
      "addr": txtAddress.trim(),
      "mobile": txtMobile.trim()
    };
    const res = await axios.post(BASE_MALL_URL + "/mall4cloud_user/user_addr/createUserAddress", newAddress,
      { // 第三个参数：配置对象（包含headers）
        headers: {
          "Authorization": localStorage.getItem('TOKEN'),
          "Content-Type": "application/json"
        }
      }
    )

    new_created_address = newAddress//res.data
    // setAddresses([...addresses, new_created_address]);
    const address_res = await axios.post(BASE_MALL_URL + "/mall4cloud_user/ua/user/useraddrlist",
      { "walletAddress": wallet_address },
      {
        headers: {
          "Authorization": localStorage.getItem('TOKEN'),
          "Content-Type": "application/json"
        }
      });
    if (address_res.data['success'] == true && address_res.data) {
      const address_list = address_res.data.data;
      setAddresses(address_list);
      setVisible(true)
      setOptions(address_list.map(addr => ({
        label: `${addr.addr}`,
        value: addr.addrId
      })));
    }
    setSelectedValue(new_created_address.addrId);
    setSelectedLabel(new_created_address.name);

    setAddNew(false);
    setAddNewVisible(true);
  };

  const selectedAddressDetails = addresses.find(address => address.addrId === selectedValue);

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
            chosen_product: {
            "spuId": itemId,
              "sku_id": sku_id,
              "shop_id": shopId
            },
            chosen_address: selectAddress,
            payment_type: "usdc",
            status: "finish",
            token: localStorage.getItem('TOKEN')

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
          chosen_product: {
            "spuId": itemId,
            "sku_id": sku_id,
            "shop_id": shopId
          },
          chosen_address: selectAddress,
          token: localStorage.getItem('TOKEN'),
          payment_type: "usdc",
          status: "failed",
          err_message: "Transaction canceled."
        }
      });
    }
  };

  const truncateNumber = (number) => {
    return `${number.slice(0, 3)}***${number.slice(-4)}`
  }

  return (
    <Card className="ShopConfirmCard">
      {
        currentView === 'main' && <CardHeader className='p-0'>
          <CardTitle className='ShopConfirmCardTit p-3'>Please confirm the purchase information</CardTitle>
        </CardHeader>
      }

      {
        showLoading ? <Loading></Loading> : <>
          {
            !isRegistered &&
            (
              <>
                <Label className="font-bold" style={{ padding: '20px 0', display: 'inline-block' }}>Please register a account first:</Label>&nbsp;&nbsp;
                <div style={{}}>
                  <div className="ShopMarkBottomInfo " style={{ paddingBottom: '20px' }} >
                    <Label htmlFor="txtName" className="ShopConfirmLabelText">Email:</Label>&nbsp;
                    <Input id="txtEmail" className={'registInput'} style={{}} value={txtEmail} onChange={handleEmail} required /> {/* Add required attribute */}
                    {errors.email && <p className="text-red-500 text-sm mt-1">{errors.email}</p>}
                  </div>
                  <div className="ShopMarkTopInfo">
                    <div style={{ marginRight: '16px' }}>
                      <Label htmlFor="txtPassword" className="ShopConfirmLabelText">Password:</Label>&nbsp;
                      <Input id="txtPassword" style={{}} value={txtPassword} onChange={handlePassword} required /> {/* Add required attribute */}
                      {errors.password && <p className="text-red-500 text-sm mt-1">{errors.password}</p>}

                    </div>
                    <div>
                      <Label htmlFor="txtRepassword" className="ShopConfirmLabelText">Re-Password:</Label>&nbsp;
                      <Input id="txtRepassword" style={{}} value={txtRepassword} onChange={handleRepassword} required /> {/* Add required attribute */}
                      {errors.repassword && <p className="text-red-500 text-sm mt-1">{errors.repassword}</p>} {/* Display error */}

                    </div>
                  </div>

                </div>
                <Button onClick={handleRegister} className='buyButton w-[120px] h-[40px]' style={{ width: '120px', height: '40px', margin: '20px 0' }}>Register</Button>
              </>
            )}
          {isRegistered && (
            <>
              <div className='p-0'>

                {/* Product Info */}
                {
                  currentView === 'main' && <div className="flex OrderListHeaderInfo" style={{ padding: '16px 0' }}>
                    <img
                      src={image_url}
                      width={80}
                      className=" object-cover"
                    />
                    <div className="goodsDetail flex flex-col">
                      <div> {name}</div>
                    </div>
                    <div className="flex flex-col items-end goodsDetailInfo">
                      <span className="">¥{price}</span>
                      <span className="">×1</span>
                    </div>
                  </div>
                }
                {
                  currentView === 'main' && <hr style={{ marginBottom: '16px' }} />
                }

                <ChatIntegrationNative Token={localStorage.getItem('TOKEN')} WalletAddress={wallet_address} setselectAddress={setselectAddress} currentView={currentView} setCurrentView={setCurrentView} ></ChatIntegrationNative>
              </div>






              {isVisible && currentView === 'main' ? (
                <>
                  <div className="ShopLabelValueText" style={{ padding: '16px 0' }}>Payment Method</div>
                  <CardFooter className=' ShopConfirmFooterDom p-0 '>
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
                  </CardFooter>
                </>
              ) : ""}
              {
                currentView === 'main' && <div className="ShopMarktestText pt-[16px]" >
                  <Info style={{ width: '12px', height: '12px', marginRight: "6px" }} />
                  <div className="text">Important: You are about to make a test payment! You will pay the actual amount but will not receive the goods.</div>
                </div>
              }

            </>
          )}

        </>
      }

    </Card>)
}