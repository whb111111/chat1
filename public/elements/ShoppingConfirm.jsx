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
  const { id, image_url, name, price, id_index, wallet_address, mall_account_name } = props;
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
  const [showPayment, setShowPayment] = useState(false);
  const [paymentProps, setPaymentProps] = useState({});

  const [qrUrl, setQrUrl] = useState(""); // 新增 qrUrl 状态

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
        payment_type: "paypal",
        username: selectedAddressDetails.consignee,
        address: selectedAddressDetails.addr,
        mobile: selectedAddressDetails.mobile
      }
    });
  };
  const BASE_MALL_URL = "https://avatar.sr007.com";
  qr_url = "";
  payment_type = "";

  const handleWeChatCheckout = async (event, itemId) => {
    setVisible(false);
    setConfirm(true);

    try {

      payment_type = "wechat";
      username = selectedAddressDetails.consignee;
      address = selectedAddressDetails.addr;
      mobile = selectedAddressDetails.mobile;
      //  const orderidres = await axios.post(
      //         BASE_MALL_URL+"/mall4cloud_user/a/order/get_order_id",
      //         {
      //         },
      //         {
      //           headers: {
      //             "Content-Type": "application/json",
      //             "Authorization": localStorage.getItem('TOKEN')
      //           }
      //         }
      //       );

      //  alert(JSON.stringify(orderidres));
      //  order_id = orderidres.data.data;
      // console.log(order_id,'order_idorder_id');
      order_id = Date.now() + "";
      const res = await axios.post(
        "https://sr007.com/checkout/orders/submit",
        {
          "order_id": order_id,
          "item_name": name,
          "item_price": price,
          "item_count": 1
        },
        {
          headers: {
            "Content-Type": "application/json"
          }
        }
      );
      let is_registered = false;

      // 正确获取二维码链接
      if (res && res.data.qr_url) {
        setQrUrl(res.data.qr_url); // 设置 qrUrl 状态
        setPaymentProps({
          qr_url: res.data.qr_url,
          payment_type: "wechat",
          order_id: order_id,
          // 其它需要的参数
        });
        setShowPayment(true);



        const orderres = await axios.post(
          "/front/create_order_manual",
          {
            "address_name": username,
            "address": address,
            "mobile": mobile,
            "product_id": itemId,
            "wallet_address": wallet_address,
            "token": localStorage.getItem('TOKEN'),
            "orderId": order_id
          },
          {
            headers: {
              "Content-Type": "application/json"
            }
          }
        );



      } else {
        console.log("No QR code returned!");
      }
    } catch (err) {
      console.log("WeChat order failed: " + (err?.message || err));
    }

    callAction({
      name: "shopping_checkout_wx",
      payload: {
        id: itemId,
        payment_type: "wechat",
        "order_id": order_id,
        username: selectedAddressDetails.consignee,
        address: selectedAddressDetails.addr,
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
        username: selectedAddressDetails.consignee,
        address: selectedAddressDetails.addr,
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
            id: itemId,
            payment_type: "usdc",
            status: "finish",
            username: selectedAddressDetails.consignee,
            address: selectedAddressDetails.addr,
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

  const truncateNumber = (number) => {
    return `${number.slice(0, 3)}***${number.slice(-4)}`
  }

  return (
    <Card className="ShopConfirmCard">
      <CardHeader className='p-0'>
        <CardTitle className='ShopConfirmCardTit p-3'>Please confirm the purchase information</CardTitle>
      </CardHeader>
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
              <CardContent className='p-0 pt-3'>
                <div className="shopConfirmShow">
                  <div className='pt-3 ' style={{ margin: '20px 24px 20px 0' }}>
                    <img
                      src={image_url}
                      className="w-20 h-auto object-cover " // Adjust size and add float/margin
                      style={{ margin: '20px 24px 20px 0', width: '124px' }}
                    />
                  </div>
                  <CardDescription>
                    <div className=" ShopConfirmInfos " style={{ paddingTop: '50px' }}>
                      <div>  <Label className="ShopLabelText">Product Name:</Label><span className='ShopLabelValueText'>{name}</span> </div>
                      <div>
                        <Label className="ShopLabelText">Quantity:</Label><span className='ShopLabelValueText'>1</span>
                      </div>
                      <div>
                        <Label className="ShopLabelText">Amount:</Label><span className='ShopLabelValueText ShopLabelValuePriceText' style={{ "color": "var(--shopPrice)", fontSize: '20px' }}>¥{price}</span>
                      </div>
                    </div>
                  </CardDescription>
                </div>

                <hr style={{ marginBottom: '20px' }} />
                <CardDescription className='p-0'>
                  {!(isAddNew || isConfirm) && (
                    <div style={{ padding: ' 0' }}>
                      <Label className="ShopLabelText">Choose Recipient address or create one:</Label>
                      &nbsp;&nbsp;
                      <DropdownMenu open={isOpen} onOpenChange={setIsOpen}>
                        <DropdownMenuTrigger asChild>
                          <Button variant="outline" className='ShopMarkSelectLabel px-2 py-1' >
                            {selectedLabel || "Pick up an address"}

                            {isOpen ? <ChevronUp className="h-4 w-4 text-gray-500" /> : <ChevronDown className="h-4 w-4 text-gray-500" />}
                          </Button>

                        </DropdownMenuTrigger>
                        <DropdownMenuContent className='ShopConfirmDropdownMenuContent'>
                          {/* <DropdownMenuLabel>Reserved Addresses</DropdownMenuLabel> */}
                          {/* <DropdownMenuSeparator /> */}

                          {options.length > 0 ? (

                            <DropdownMenuGroup className='ShopDropContentDom'>

                              {
                                options.map((option) => (
                                  <DropdownMenuItem
                                    key={option.value}
                                    onSelect={() => handleSelect(option.value, option.label)}
                                    className={selectedValue === option.value ? "activeItem DropItemMenu " : " DropItemMenu"}
                                  >
                                    {option.label}
                                  </DropdownMenuItem>
                                ))
                              }


                            </DropdownMenuGroup>
                          ) : (
                            <DropdownMenuItem disabled>No addresses available</DropdownMenuItem>
                          )}
                          <DropdownMenuSeparator className='DropLine' />
                          <DropdownMenuItem onSelect={handleAddNew} className='DropCenter flex items-center center justify-center DropItemMenuAdd' >
                            <Plus />
                            Add new
                          </DropdownMenuItem>
                        </DropdownMenuContent>

                      </DropdownMenu>
                    </div>
                  )}
                  {isAddNew && (
                    <>
                      <div style={{ padding: '0' }}>
                        <div className="ShopMarkTopInfo">
                          <div className="mr-3" style={{ marginRight: '16px' }}>
                            <Label htmlFor="txtName" className="ShopConfirmLabelText">Name:</Label>&nbsp;
                            <Input id="txtName" className={{}} value={txtName} onChange={handleName} required /> {/* Add required attribute */}
                            {errors.name && <p className="text-red-500 text-sm mt-1">{errors.name}</p>} {/* Display error */}
                          </div>

                          <div>
                            <Label htmlFor="txtMobile" className="ShopConfirmLabelText">Mobile Phone:</Label>&nbsp;
                            <Input id="txtMobile" value={txtMobile} onChange={handleMobile} required /> {/* Add required attribute */}
                            {errors.mobile && <p className="text-red-500 text-sm mt-1">{errors.mobile}</p>} {/* Display error */}

                          </div>
                        </div>
                        <div className="ShopMarkBottomInfo  " style={{ paddingTop: '20px' }}>
                          <Label htmlFor="txtAddress" className="ShopConfirmLabelText">Address:</Label>&nbsp;
                          <Input id="txtAddress" value={txtAddress} onChange={handleAddress} required /> {/* Add required attribute */}
                          {errors.address && <p className="text-red-500 text-sm mt-1">{errors.address}</p>} {/* Display error */}
                        </div>
                      </div>

                      <Button onClick={handleSave} className='buyButton w-[160px] h-[40px]' style={{ width: '160px', height: '40px', margin: '20px 0' }}>Save New Address</Button>
                    </>
                  )}

                  <br />

                  {!isAddNew && (
                    <>
                      <Label className="ShopLabelValueText   " style={{ padding: '14px 0 0 0' }} >Recipient information:</Label>
                      {selectedAddressDetails ? (
                        <div style={{ padding: '16px 0 20px 0' }}>
                          <div className="shopRecipientDom">
                            <div className="userDom">
                              <span>{selectedAddressDetails.consignee}</span>
                              <span>{truncateNumber(selectedAddressDetails.mobile)}</span>
                            </div>
                            <div className="addressDom">
                              {selectedAddressDetails.addr}
                            </div>
                          </div>
                          {/* <div className="ShopMarkTopInfo">
                        <div className="mr-3" style={{ marginRight: '1rem' }}>
                          <div className="ShopConfirmLabelText ">Name:</div>
                          <div className="ShopMarkValueShow pl-3">{selectedAddressDetails.name}</div>
                        </div>

                        <div>
                          <div className="ShopConfirmLabelText ">Mobile Phone:</div>
                          <div className="ShopMarkValueShow pl-3">{selectedAddressDetails.mobile}</div>

                        </div>
                      </div>
                      <div className="ShopMarkBottomInfo pt-3 " style={{ paddingTop: '20px' }}>
                        <div className="ShopConfirmLabelText ">Address:</div>
                        <div className="ShopMarkValueShow pl-3">{selectedAddressDetails.desc}</div>
                      </div> */}
                        </div>
                      ) : (
                        <p style={{ padding: '20px 0' }}>No address selected. Please choose one from the dropdown or add a new one.</p>
                      )}
                    </>
                  )}
                </CardDescription>

              </CardContent>
              {isVisible ? (
                <>
                  <hr />
                  <div className="ShopLabelValueText" style={{ padding: '20px 0' }}>Payment Method</div>
                </>) : ""}

              {isVisible ? (
                <>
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

              <div className="ShopMarktestText" >
                <Info style={{ width: '12px', height: '12px', marginRight: "6px" }} />
                <div className="text">Important: You are about to make a test payment! You will pay the actual amount but will not receive the goods.</div>
              </div>
            </>
          )}

        </>
      }
      {qrUrl && (
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", margin: "24px 0" }}>
          <div style={{ marginBottom: 14 }}>Please scan the QR code to complete the payment.</div>
          <img src={qrUrl} alt="WeChat Pay QR" style={{ width: 180, height: 180, display: "block" }} />
        </div>
      )}
    </Card>)
}