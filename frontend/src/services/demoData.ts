import type { CompanyFinancials } from './financialService';

/**
 * SAMPLE DATA ONLY – fictional companies, invented numbers (USD millions).
 * Used so charts and layouts are visible before the backend exposes structured
 * financial metrics. Every screen that shows it carries a "Sample data" label.
 * Some values are deliberately null to exercise the "Not available" states.
 */
export const DEMO_COMPANIES: CompanyFinancials[] = [
  {
    company: 'Northwind Industrial (sample)',
    currency: 'USD',
    source: 'demo',
    years: [
      { year: 2022, label: 'FY2022', values: { revenue: 3820, grossProfit: 1260, operatingIncome: 540, netIncome: 402, totalAssets: 5120, totalLiabilities: 2980, totalEquity: 2140, operatingCashFlow: 610, investingCashFlow: -340, financingCashFlow: -190, freeCashFlow: 330 } },
      { year: 2023, label: 'FY2023', values: { revenue: 4150, grossProfit: 1410, operatingIncome: 598, netIncome: 447, totalAssets: 5480, totalLiabilities: 3090, totalEquity: 2390, operatingCashFlow: 655, investingCashFlow: -410, financingCashFlow: -150, freeCashFlow: 342 } },
      { year: 2024, label: 'FY2024', values: { revenue: 4390, grossProfit: 1502, operatingIncome: 611, netIncome: 452, totalAssets: 5790, totalLiabilities: 3210, totalEquity: 2580, operatingCashFlow: 702, investingCashFlow: -390, financingCashFlow: -240, freeCashFlow: 389 } },
      { year: 2025, label: 'FY2025', values: { revenue: 4820, grossProfit: 1688, operatingIncome: 702, netIncome: 531, totalAssets: 6240, totalLiabilities: 3370, totalEquity: 2870, operatingCashFlow: 781, investingCashFlow: -450, financingCashFlow: -260, freeCashFlow: 421 } },
    ],
  },
  {
    company: 'Harbor & Pine Foods (sample)',
    currency: 'USD',
    source: 'demo',
    years: [
      { year: 2022, label: 'FY2022', values: { revenue: 9120, grossProfit: 2740, operatingIncome: 880, netIncome: 610, totalAssets: 11200, totalLiabilities: 7300, totalEquity: 3900, operatingCashFlow: 1040, investingCashFlow: -520, financingCashFlow: -430, freeCashFlow: 690 } },
      { year: 2023, label: 'FY2023', values: { revenue: 9560, grossProfit: 2810, operatingIncome: 905, netIncome: 622, totalAssets: 11480, totalLiabilities: 7410, totalEquity: 4070, operatingCashFlow: 1090, investingCashFlow: -560, financingCashFlow: -440, freeCashFlow: 710 } },
      { year: 2024, label: 'FY2024', values: { revenue: 9740, grossProfit: 2890, operatingIncome: 951, netIncome: 677, totalAssets: 11710, totalLiabilities: 7480, totalEquity: 4230, operatingCashFlow: 1160, investingCashFlow: -590, financingCashFlow: -470, freeCashFlow: 760 } },
      { year: 2025, label: 'FY2025', values: { revenue: 10010, grossProfit: 3010, operatingIncome: 988, netIncome: 701, totalAssets: 11960, totalLiabilities: 7520, totalEquity: 4440, operatingCashFlow: 1215, investingCashFlow: -610, financingCashFlow: -500, freeCashFlow: 801 } },
    ],
  },
  {
    company: 'Kestrel Semiconductor (sample)',
    currency: 'USD',
    source: 'demo',
    years: [
      { year: 2022, label: 'FY2022', values: { revenue: 2210, grossProfit: null, operatingIncome: 310, netIncome: 244, totalAssets: 3480, totalLiabilities: 1260, totalEquity: 2220, operatingCashFlow: 402, investingCashFlow: -280, financingCashFlow: 40, freeCashFlow: 190 } },
      { year: 2023, label: 'FY2023', values: { revenue: 2790, grossProfit: 1410, operatingIncome: 470, netIncome: 372, totalAssets: 4020, totalLiabilities: 1410, totalEquity: 2610, operatingCashFlow: 560, investingCashFlow: -350, financingCashFlow: -60, freeCashFlow: 288 } },
      { year: 2024, label: 'FY2024', values: { revenue: 3380, grossProfit: 1790, operatingIncome: 640, netIncome: 505, totalAssets: 4760, totalLiabilities: 1620, totalEquity: 3140, operatingCashFlow: 745, investingCashFlow: -520, financingCashFlow: -110, freeCashFlow: 401 } },
      { year: 2025, label: 'FY2025', values: { revenue: 4040, grossProfit: 2220, operatingIncome: 818, netIncome: 640, totalAssets: 5620, totalLiabilities: 1880, totalEquity: 3740, operatingCashFlow: 960, investingCashFlow: -690, financingCashFlow: -180, freeCashFlow: 512 } },
    ],
  },
];
