import "./styles.css";

export const metadata = {
  title: "Quant Trading Dashboard",
  description: "A-share quant trading dashboard",
};

export const viewport = {
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
