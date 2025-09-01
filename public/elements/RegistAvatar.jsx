import { useEffect, useState } from "react";
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/button';


export default function RegistAvatar() {
    const { wallet_address } = props;
    // const wallet_address = '0xAb91aDFa0D308a21EF13d495f924a8114BcB784b'
    const BASE_MALL_URL = "https://avatar.sr007.com"
    const [isRegister, setisRegister] = useState(false)
    const [userAvatarInfo, setuserAvatarInfo] = useState('')
    const [txtEmail, setEmail] = useState('');
    const [txtPassword, setPassword] = useState('');
    const [txtRepassword, setRepassword] = useState('');
    const [errors, setErrors] = useState({})


    //查询商城是否注册
    const queryUserIsRegister = async () => {
        try {
            const response = await fetch(`${BASE_MALL_URL}/mall4cloud_user/ua/user/get_info_wallet_address`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(
                    { walletAddress: wallet_address }
                )
            })
            if (response.ok && response.status === 200) {
                const result = await response.json();
                console.log(result, 'chaxun');
                if (result && result.data) {
                    const { data } = result
                    const { token, userId, nickName } = data
                    if (userId) {//商城注册成功了
                        if (token) {
                            localStorage.setItem('TOKEN', token)
                            setuserAvatarInfo(nickName)
                            setisRegister(true)
                        }
                    } else { //没有注册商城

                    }

                }


            } else {
                throw new Error('Network response was not ok');
            }
        } catch (error) {
            throw new Error('Network response was not ok');
        }
    }
    //用户登录商城
    const userToLogin = async (userName, password) => {
        try {
            const Params = {
                principal: userName,
                credentials: password,
                sysType: 0
            }
            const response = await fetch(`${BASE_MALL_URL}/mall4cloud_auth/ua/login_chat`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(
                    Params
                )
            })
            if (response.ok && response.status === 200) {
                const result = await response.json();
                console.log(result, '登录成功');
                if (result && result.data) {
                    const { uid, userId, userName,token } = result.data
                    localStorage.setItem('TOKEN', result.data.token)
                    callAction({
                        name: "RegistAvatar",
                        payload: {
                            username: userName,
                            uid: uid,
                            userid: userId,
                            token: token,
                            source:"login"
                        }
                    });
                
                const saveParams = {
                  "userId": result.data["userId"],
                  "token": token
                }
                 const response = await fetch(`${BASE_MALL_URL}/mall4cloud_user/ua/user/chatsavetoken`, {
                  method: 'POST',
                   headers: {
                    'Content-Type': 'application/json',
                   },
                    body: JSON.stringify(
                    saveParams
                )})
                console.log(response,'保存token')
                }

            } else {
                throw new Error('Network response was not ok');
            }
        } catch (error) {
            throw new Error('Network response was not ok');
        }
    }
    //用户注册商城
    const userToRegist = async () => {
        try {
            const Params = {
                "walletAddress": wallet_address,
                "nickName": txtEmail.trim(),
                "userName": txtEmail.trim(),
                "password": txtPassword.trim()
            }

           

            const response = await fetch(`${BASE_MALL_URL}/mall4cloud_user/ua/user/chatregister`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(
                    Params
                )
            })
            if (response.ok && response.status === 200) {
                const result = await response.json();
                console.log(result, '注册');
                if (result && result.code=="00000" &&　result.data) {
                    const { accessToken } = result.data
                    setisRegister(true)
                    //localStorage.setItem('TOKEN', accessToken)
                    userToLogin(txtEmail.trim(), txtPassword.trim())
                    setuserAvatarInfo(txtEmail)
                } else {
                    setErrors({ email: "Username already exists, please use a different email" });
                }

            } else {
                throw new Error('Network response was not ok');
            }
        } catch (error) {
            throw new Error('Network response was not ok');
        }
    }
    //点击注册
    const handleRegister = async () => {
        const registerErrors = {};
        if (!txtEmail.trim()) {
            registerErrors.email = "Email is required.";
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
         const response = await fetch(`${BASE_MALL_URL}/mall4cloud_user/ua/user/get_info_wallet_address`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(
                    { walletAddress: wallet_address }
                )
            })
            if (response.ok && response.status === 200) {
                const result = await response.json();
                console.log(result, 'chaxun');
                if (result && result.data) {
                    const { data } = result
                    const { token, userId, nickName } = data
                    if (userId) {//商城注册成功了
                        console.log("已注册：userid"+userId);
                    } else {
                        userToRegist()
                    }
                }
            }
        
        
    }

    const handleEmail = (e) => {
        setEmail(e.target.value)
        setErrors(prev => ({ ...prev, password: '' }));
    }

    function handlePassword(e) {
        setPassword(e.target.value);
        setErrors(prev => ({ ...prev, password: '' }));
    }

    function handleRepassword(e) {
        setRepassword(e.target.value);
        setErrors(prev => ({ ...prev, repassword: '' }));
    }

    useEffect(() => {
        queryUserIsRegister()
        return () => {
        }
    }, [])


    return (
        <div className="">
            {
                !isRegister &&
                (
                    <>
                        <Label className="font-bold" style={{ padding: '20px 0', display: 'inline-block' }}>Please register a account first:</Label>&nbsp;&nbsp;
                        <div style={{}}>
                            <div className="ShopMarkBottomInfo " style={{ paddingBottom: '20px' }} >
                                <Label htmlFor="txtName" className="ShopConfirmLabelText">Email:</Label>&nbsp;
                                <Input id="txtEmail" className={'registInput'} style={{}} value={txtEmail} onChange={handleEmail} required />
                                {errors.email && <p className="text-red-500 text-sm mt-1">{errors.email}</p>}
                            </div>
                            <div className="ShopMarkTopInfo">
                                <div style={{ marginRight: '16px' }}>
                                    <Label htmlFor="txtPassword" className="ShopConfirmLabelText">Password:</Label>&nbsp;
                                    <Input id="txtPassword" type="password" style={{}} value={txtPassword} onChange={handlePassword} required />
                                    {errors.password && <p className="text-red-500 text-sm mt-1">{errors.password}</p>}

                                </div>
                                <div>
                                    <Label htmlFor="txtRepassword" className="ShopConfirmLabelText">Re-Password:</Label>&nbsp;
                                    <Input id="txtRepassword" type="password" style={{}} value={txtRepassword} onChange={handleRepassword} required />
                                    {errors.repassword && <p className="text-red-500 text-sm mt-1">{errors.repassword}</p>} {/* Display error */}

                                </div>
                            </div>

                        </div>
                        <Button onClick={handleRegister} className='buyButton w-[120px] h-[40px]' style={{ width: '120px', height: '40px', margin: '20px 0' }}>Register</Button>
                    </>
                )
            }
            {
                isRegister && <>

             
                </>
            }
        </div>
    );
}