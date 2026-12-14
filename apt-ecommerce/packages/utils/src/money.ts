/** Money is stored as integer rupees. Only format at the edge. */
export const formatMoney = (value: number) => `₹${value.toLocaleString("en-IN")}`;

export const formatMoneyWithPaise = (value: number) =>
  `₹${value.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
