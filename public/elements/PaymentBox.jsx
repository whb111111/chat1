import { useState } from "react";
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

export default function PaymentBox(props) {
  const { order_id = "", default_payment = "wechat", default_amount = "" } = props || {};

  const [amount, setAmount] = useState(String(default_amount || ""));
  const [paymentType, setPaymentType] = useState(default_payment || "wechat");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function handleGeneratePayment() {
    setError(null);
    setLoading(true);
    try {
      if (!order_id) throw new Error("Missing order id");
      if (!amount) throw new Error("Missing amount");
      callAction({
        name: 'payment_init',
        payload: { order_id, amount: Number(amount), payment_type: paymentType }
      });
    } catch (e) {
      setError(e.message || 'Init payment failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col items-start space-y-2 w-full">
      <div className="flex items-center space-x-2 w-full">
        <span>Order Id</span>
        <Input type="text" value={order_id} disabled className="w-64" />
      </div>
      <div className="flex items-center space-x-2 w-full">
        <span>Amount</span>
        <Input type="number" value={amount} onChange={e => setAmount(e.target.value)} className="w-32" placeholder="Enter amount" />
        <span>Payment</span>
        <select
          value={paymentType}
          onChange={e => setPaymentType(e.target.value)}
          className="border rounded px-2 py-1 text-sm"
        >
          <option value="wechat">WeChat</option>
          <option value="alipay">Alipay</option>
          <option value="usdc">USDC</option>
        </select>
        <Button onClick={handleGeneratePayment} disabled={loading || !order_id || !amount}>
          {loading ? 'Generating...' : 'Generate Payment'}
        </Button>
      </div>
      {error && (
        <div className="w-full mt-2">
          <span className="text-red-600 text-xs">{error}</span>
        </div>
      )}
    </div>
  );
}


