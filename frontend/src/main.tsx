import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ConfigProvider, theme } from "antd";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import App from "./App";
import { I18nProvider } from "./i18n";
import "./index.css";

const queryClient = new QueryClient();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ConfigProvider
      theme={{
        algorithm: theme.darkAlgorithm,
        token: {
          colorPrimary: "#5b8cff",
          colorInfo: "#5b8cff",
          colorBgBase: "#070b14",
          colorBgContainer: "#0e1628",
          colorBgElevated: "#121c33",
          colorBorder: "#243049",
          colorBorderSecondary: "rgba(148, 163, 184, 0.14)",
          colorText: "#e8eefb",
          colorTextSecondary: "#8fa0bf",
          borderRadius: 10,
          fontFamily: "'Inter', 'Segoe UI', system-ui, -apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif",
        },
      }}
    >
      <QueryClientProvider client={queryClient}>
        <I18nProvider>
          <App />
        </I18nProvider>
      </QueryClientProvider>
    </ConfigProvider>
  </StrictMode>,
);
