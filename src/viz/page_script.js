/*
Behaviour of the chart page. It runs in the browser, without Python (decision 59).

WHAT THIS SCRIPT DOES
  - Reads the settings and the data of each company that build_chart_page.py wrote into the page.
  - Draws price and volume, and the indicators the reader turns on, in layers (decision 78): moving
    averages, Parabolic SAR, Ichimoku, average volume, RSI, MACD in two parts, its difference from
    the signal line and the two lines (decision 76), ADX, Stochastic, CCI, %B, rate of change,
    Bollinger Bands and their width, Keltner Channels, ATR, historical volatility, MFI, Chaikin, OBV,
    Accumulation/Distribution, 52-week high and low, support and resistance (decision 70), and
    dividends as dotted vertical lines (decision 79). Which menu each one is in: decision 81.
  - Shows a header with the last close, its change and the date of the data (decision 71).
  - Always marks the known data problems, with a note, and warns next to the returns (decision 69).
  - On every change of dates: redraws only the days on screen, fits the vertical axes to them
    (decisions 59 and 67) and recalculates total return and price return between the first and the
    last visible day.

RULES
  - The horizontal position of a day is its number in the ticker's own list of available days
    (0, 1, 2...). So days without trading take no space (decision 74).
  - Indicator values are only read, never calculated here (decision 40).

WHAT THIS SCRIPT DOES NOT DO
  - Load anything from the internet, or give any opinion on the values.
*/
"use strict";

const settings = JSON.parse(document.getElementById("page-settings").textContent);
const colours = settings.colours;
const chartElement = document.getElementById("chart");
const chartMargins = { left: 64, right: 16, top: 6, bottom: 32 };
const fewestDaysOnScreen = 5;

// The layers the reader can turn on. All are off when the page opens (decision 78).
// First "Clean", then the layers with their own button, then one menu per question an indicator
// answers (decisions 80 and 81). A menu without indicators is shown but cannot be opened.
const layersWithOwnButton = [
  { name: "dividends", text: "Dividends" },
  { name: "average_volume", text: "Average volume" },
];
const indicatorMenus = [
  { title: "Direction", layers: [
    { name: "moving_averages", text: "Moving averages (SMA 50 and 200)",
      explanation: "The average close of the last 50 and 200 days. Shows the direction without the daily noise." },
    { name: "short_averages", text: "Short averages (SMA 20, EMA 20 and 50)",
      explanation: "They react faster to the price. An EMA gives more weight to the latest days." },
    { name: "macd", text: "MACD",
      explanation: "The distance between a faster and a slower average. Shows whether a move is gaining or losing strength." },
    { name: "adx", text: "ADX 14",
      explanation: "How strong the trend is, from 0 to 100, whether up or down. +DI and -DI compare upward and downward moves." },
    { name: "parabolic_sar", text: "Parabolic SAR",
      explanation: "Dots that follow the price: below it while it rises, above it while it falls." },
    { name: "ichimoku", text: "Ichimoku 9, 26, 52",
      explanation: "Lines halfway between the high and the low of several periods. Two of them form a cloud, drawn 26 days ahead." },
  ] },
  { title: "Speed", note: "RSI, Stochastic, CCI and %B mostly measure the same thing: when they agree, it is not extra confirmation.", layers: [
    { name: "rsi", text: "RSI 14",
      explanation: "Compares recent rises with recent falls, from 0 to 100." },
    { name: "stochastic", text: "Stochastic 14, 3, 3",
      explanation: "Where the close is between the lowest and the highest price of the last 14 days, from 0 to 100." },
    { name: "cci", text: "CCI 20",
      explanation: "How far the price is from its 20-day average, compared with its usual distance." },
    { name: "percent_b", text: "%B 20, 2",
      explanation: "Where the price is between the Bollinger Bands: 0 is the lower band, 1 is the upper one." },
    { name: "roc", text: "Rate of change (ROC 21, 63 and 252)",
      explanation: "The price change over about 1, 3 and 12 months, in %, dividends included. It has its own panel." },
  ] },
  { title: "Size of moves", layers: [
    { name: "bollinger", text: "Bollinger Bands 20, 2",
      explanation: "Two lines, two standard deviations above and below the 20-day average (SMA 20). They widen when the price varies more." },
    { name: "keltner", text: "Keltner Channels 20, 2 x ATR 10",
      explanation: "Similar bands around the EMA 20, but their width comes from the average daily range (ATR)." },
    { name: "atr", text: "ATR 14 (% of the price)",
      explanation: "The average range of a day, from its low to its high, gaps between days included." },
    { name: "historical_volatility", text: "Historical volatility (21 and 252)",
      explanation: "How strongly the price swings from day to day, over the last 21 and 252 days. Written as a yearly pace: it is not the price change." },
    { name: "bollinger_width", text: "Bollinger width",
      explanation: "The distance between the two Bollinger Bands, in % of the 20-day average. Low values mean a calm period." },
  ] },
  { title: "Volume", layers: [
    { name: "mfi", text: "Money Flow Index (MFI 14)",
      explanation: "Like the RSI, but days when more money was traded count more. From 0 to 100." },
    { name: "chaikin", text: "Chaikin Money Flow 20",
      explanation: "Above 0: over 20 days, prices mostly closed near the high of the day. Below 0: near the low. Days with more volume count more." },
    { name: "obv", text: "On-Balance Volume (OBV)",
      explanation: "A running total: adds the volume of the day when the price rises, subtracts it when it falls. Only its direction matters." },
    { name: "accumulation_distribution", text: "Accumulation/Distribution",
      explanation: "Also a running total, but each day counts by how near the close is to the high or the low. Only its direction matters." },
  ] },
  { title: "Key levels", layers: [
    { name: "high_low_52_weeks", text: "52-week high and low",
      explanation: "The highest and the lowest price of the last 52 weeks, on each day." },
    { name: "support_and_resistance", text: "Support and resistance",
      explanation: "The most recent turning points: the last low below the price and the last high above it. Not the nearest or the strongest." },
  ] },
];

// Every panel from top to bottom: its vertical axis, its height in pixels, and the layers that show
// it (none = always shown). The price panel takes the space the hidden panels leave free.
const panels = [
  { name: "price", axis: "y" },
  { name: "volume", axis: "y2", height: 88 },
  { name: "rsi", axis: "y3", height: 132, layers: ["rsi"] },
  { name: "stochastic", axis: "y8", height: 132, layers: ["stochastic"] },
  { name: "cci", axis: "y9", height: 132, layers: ["cci"] },
  { name: "percent_b", axis: "y10", height: 132, layers: ["percent_b"] },
  { name: "roc", axis: "y7", height: 104, layers: ["roc"] },
  { name: "atr", axis: "y11", height: 104, layers: ["atr"] },
  { name: "historical_volatility", axis: "y12", height: 104, layers: ["historical_volatility"] },
  { name: "bollinger_width", axis: "y13", height: 104, layers: ["bollinger_width"] },
  { name: "mfi", axis: "y14", height: 132, layers: ["mfi"] },
  { name: "chaikin", axis: "y15", height: 104, layers: ["chaikin"] },
  { name: "obv", axis: "y16", height: 104, layers: ["obv"] },
  { name: "accumulation_distribution", axis: "y17", height: 104, layers: ["accumulation_distribution"] },
  { name: "difference", axis: "y4", height: 75, layers: ["macd"] },
  { name: "macd", axis: "y5", height: 104, layers: ["macd"] },
  { name: "adx", axis: "y6", height: 132, layers: ["adx"] },
];
// The lines each layer adds to the price panel. An exponential average is dashed.
const priceLines = {
  moving_averages: [
    { column: "sma_50", name: "SMA 50", colour: colours.average_50 },
    { column: "sma_200", name: "SMA 200", colour: colours.average_200 },
  ],
  short_averages: [
    { column: "sma_20", name: "SMA 20", colour: colours.average_20 },
    { column: "ema_20", name: "EMA 20", colour: colours.average_20, style: "dashed" },
    { column: "ema_50", name: "EMA 50", colour: colours.average_50, style: "dashed" },
  ],
  bollinger: [
    { column: "bollinger_upper_20_2", name: "Bollinger upper", colour: colours.bollinger },
    { column: "bollinger_lower_20_2", name: "Bollinger lower", colour: colours.bollinger },
  ],
  keltner: [
    { column: "keltner_upper_20_10_2", name: "Keltner upper", colour: colours.keltner, style: "dashed" },
    { column: "keltner_lower_20_10_2", name: "Keltner lower", colour: colours.keltner, style: "dashed" },
  ],
  high_low_52_weeks: [
    { column: "high_52_weeks", name: "52-week high", colour: colours.level_52_weeks, distanceColumn: "distance_from_high_52_weeks" },
    { column: "low_52_weeks", name: "52-week low", colour: colours.level_52_weeks, distanceColumn: "distance_from_low_52_weeks" },
  ],
  parabolic_sar: [{ column: "parabolic_sar_002_020", name: "Parabolic SAR", colour: colours.parabolic_sar, style: "dots" }],
};
// The space between the first and the second line of these layers gets a very light colour.
const layersDrawnAsBands = ["bollinger", "keltner"];
const ichimokuLines = [
  { column: "ichimoku_conversion_9", name: "Conversion", colour: colours.ichimoku_conversion },
  { column: "ichimoku_base_26", name: "Base", colour: colours.ichimoku_base },
  { column: "ichimoku_lagging_line", name: "Lagging line", colour: colours.ichimoku_lagging_line, style: "dashed" },
];
// Panels with plain lines, each with its own button. How the vertical range is chosen (decision 67):
//   aroundZero    fits the visible values, always includes zero and has a line there
//   fromZero      starts at zero, because the values are sizes
//   visibleValues fits the visible values only: running totals, whose level means nothing (decision 36)
const linePanels = [
  { layer: "roc", axis: "y7", title: "Rate of change", unit: "percent", range: "aroundZero", lines: [
    { column: "roc_21", name: "21 days", colour: colours.rate_of_change_21 },
    { column: "roc_63", name: "63 days", colour: colours.rate_of_change_63 },
    { column: "roc_252", name: "252 days", colour: colours.rate_of_change_252 },
  ] },
  { layer: "atr", axis: "y11", title: "ATR (% of the price)", unit: "percent", range: "fromZero", lines: [
    { column: "atr_14_percent", name: "ATR 14", colour: colours.average_true_range },
  ] },
  { layer: "historical_volatility", axis: "y12", title: "Historical volatility (per year)", unit: "percent", range: "fromZero", lines: [
    { column: "historical_volatility_21", name: "21 days", colour: colours.historical_volatility_21 },
    { column: "historical_volatility_252", name: "252 days", colour: colours.historical_volatility_252 },
  ] },
  { layer: "bollinger_width", axis: "y13", title: "Bollinger width (% of the 20-day average)", unit: "percent", range: "fromZero", lines: [
    { column: "bollinger_width_20_2_percent", name: "Width 20, 2", colour: colours.bollinger },
  ] },
  { layer: "chaikin", axis: "y15", title: "Chaikin Money Flow", unit: "number", range: "aroundZero", lines: [
    { column: "chaikin_money_flow_20", name: "CMF 20", colour: colours.chaikin_money_flow },
  ] },
  { layer: "obv", axis: "y16", title: "On-Balance Volume (only the direction matters)", unit: "shares", range: "visibleValues", lines: [
    { column: "obv", name: "OBV", colour: colours.on_balance_volume },
  ] },
  { layer: "accumulation_distribution", axis: "y17", title: "Accumulation/Distribution (only the direction matters)",
    unit: "shares", range: "visibleValues", lines: [
      { column: "accumulation_distribution", name: "A/D", colour: colours.accumulation_distribution },
    ] },
];
// RSI, Stochastic, CCI, %B and MFI are drawn in the same way, each in its own panel with its own button
// (decision 84). The background is blue below the lower level and orange above the upper one. The
// vertical range is fixed, or fits the visible values and always includes the ones in mustInclude,
// so there is always coloured space beyond the levels (decisions 65 to 67).
const usualLevels = settings.usual_levels;
const oscillators = [
  {
    layer: "rsi", axis: "y3", title: "RSI", levels: usualLevels.relative_strength_index, middleLine: [50], fixedRange: [0, 100],
    lines: [{ column: "rsi_14", name: "RSI 14", colour: colours.rsi_14, decimals: 1 }],
  },
  {
    layer: "stochastic", axis: "y8", title: "Stochastic 14, 3, 3", levels: usualLevels.stochastic, middleLine: [], fixedRange: [0, 100],
    lines: [
      { column: "stochastic_d_14_3_3", name: "%D (average of %K)", colour: colours.stochastic_d, decimals: 1 },
      { column: "stochastic_k_14_3_3", name: "%K", colour: colours.stochastic_k, decimals: 1 },
    ],
  },
  {
    layer: "cci", axis: "y9", title: "CCI", levels: usualLevels.commodity_channel_index, middleLine: [], mustInclude: [-200, 200],
    lines: [{ column: "cci_20", name: "CCI 20", colour: colours.commodity_channel_index, decimals: 1 }],
  },
  {
    // Its levels are the Bollinger Bands themselves.
    layer: "percent_b", axis: "y10", title: "%B", levels: [0, 1], middleLine: [], mustInclude: [-0.5, 1.5],
    lines: [{ column: "bollinger_percent_b_20_2", name: "%B 20, 2", colour: colours.bollinger_percent_b, decimals: 2 }],
  },
  {
    layer: "mfi", axis: "y14", title: "Money Flow Index", levels: usualLevels.money_flow_index, middleLine: [50], fixedRange: [0, 100],
    lines: [{ column: "mfi_14", name: "MFI 14", colour: colours.money_flow_index, decimals: 1 }],
  },
];
// Known data problems (decision 69). An unreliable volume is marked on these panels only.
const panelsThatUseVolume = ["volume", "mfi", "chaikin", "obv", "accumulation_distribution"];
const shortNamesOfIssues = {
  unreliable_period: "unreliable data", false_price_drop: "false price drop", unreliable_volume: "unreliable volume",
};
const opacityOfIssueShading = 0.16;
// Between two panels: the dates of the upper one and the labels of the lower one.
const spaceBetweenPanels = 68;
const smallestPriceHeight = 366;
const smallestChartHeight = 760;
// A dividend is described when the mouse is at most this far from its line.
const pixelsAroundDividend = 5;

// The items last written above each panel (by showValuesOfDay). The box next to the mouse repeats them.
const itemsOfLabels = {};

// What is on screen now: the company, the first and last visible day (positions), the price axis,
// whether the price is drawn as candles, the names of the layers turned on, and whether the box next
// to the mouse holds the values of the day under it.
const view = {
  company: null, firstDay: 0, lastDay: 0, axisIsLogarithmic: false, candlesAreShown: false, layersShown: new Set(),
  boxHasValues: false,
};

// ---------------------------------------------------------------------------------------------
// Data
// ---------------------------------------------------------------------------------------------

const companiesAlreadyRead = {};

function readCompany(ticker) {
  // Each company is read only when it is first selected, so the page opens faster.
  if (!companiesAlreadyRead[ticker]) {
    companiesAlreadyRead[ticker] = JSON.parse(document.getElementById("company-" + ticker).textContent);
  }
  return companiesAlreadyRead[ticker];
}

function firstDayOfLastYears(dates, numberOfYears) {
  // Calendar years counted back from the ticker's own last date (decision 60). Dates are
  // YYYY-MM-DD text, so comparing the text compares the dates. No earlier data: day 0.
  const lastDate = dates[dates.length - 1];
  const startDate = String(Number(lastDate.slice(0, 4)) - numberOfYears) + lastDate.slice(4);
  return dates.findIndex((date) => date >= startDate);
}

function percentageChange(values, firstDay, lastDay) {
  return 100 * (values[lastDay] / values[firstDay] - 1);
}

function dividendsOnScreen() {
  // One item per dividend between the first and the last visible day.
  const { days, amounts, percents } = view.company.dividends;
  return days
    .map((day, position) => ({ day, amount: amounts[position], percent: percents[position] }))
    .filter(({ day }) => day >= view.firstDay && day <= view.lastDay);
}

function issuesOnScreen() {
  return view.company.known_issues.filter((issue) => issue.first_day <= view.lastDay && issue.last_day >= view.firstDay);
}

function issueIsOnPanel(issue, panelName) {
  return issue.type !== "unreliable_volume" || panelsThatUseVolume.includes(panelName);
}

function priceLinesShown() {
  return Object.keys(priceLines).filter((layer) => view.layersShown.has(layer)).flatMap((layer) => priceLines[layer]);
}

function linePanelsShown() {
  return linePanels.filter(({ layer }) => view.layersShown.has(layer));
}

function levelsOnLastDay() {
  // Support and resistance as known on the last day on screen (decision 70). The stored value of
  // that day decides the level; the swing points only add its dates.
  const { company, lastDay } = view;
  const closes = company.columns.close;
  return [["Support", "support", "low"], ["Resistance", "resistance", "high"]].map(([name, columnName, swingType]) => {
    const price = company.columns[columnName][lastDay];
    if (price === null) return { name, swingType, price };
    const { prices, days, confirmation_days: confirmationDays } = company.swing_points[swingType];
    let swing = prices.length - 1;
    while (swing >= 0 && !(confirmationDays[swing] <= lastDay && prices[swing] === price)) swing -= 1;
    if (swing < 0) throw new Error(company.ticker + ": no swing point for the " + columnName + " of " + company.dates[lastDay]);
    // Broken: the price closed on the other side at least once since the level was confirmed.
    let brokenDay = null;
    for (let day = confirmationDays[swing]; day <= lastDay && brokenDay === null; day += 1) {
      if (swingType === "low" ? closes[day] < price : closes[day] > price) brokenDay = day;
    }
    return { name, swingType, price, swingDay: days[swing], brokenDay };
  });
}

function oscillatorsShown() {
  return oscillators.filter(({ layer }) => view.layersShown.has(layer));
}

function lowestAndHighest(listsOfValues) {
  let lowest = Infinity, highest = -Infinity;
  for (const values of listsOfValues) {
    for (const value of values) {
      if (value === null) continue;
      if (value < lowest) lowest = value;
      if (value > highest) highest = value;
    }
  }
  return [lowest, highest];
}

function pointsWithCrossings(days, firstValues, secondValues) {
  // The two lines on the days where both exist, plus the exact point where they cross between two
  // days. Without those points, the blue and orange areas would overlap at every crossing.
  const points = { x: [], first: [], second: [] };
  const add = (x, first, second) => { points.x.push(x); points.first.push(first); points.second.push(second); };
  let previous = null;
  days.forEach((day, position) => {
    const first = firstValues[position], second = secondValues[position];
    if (first === null || second === null) return;
    if (previous && (previous.first - previous.second) * (first - second) < 0) {
      const share = (previous.first - previous.second) / ((previous.first - previous.second) - (first - second));
      const valueAtCrossing = previous.first + share * (first - previous.first);
      add(previous.day + share * (day - previous.day), valueAtCrossing, valueAtCrossing);
    }
    add(day, first, second);
    previous = { day, first, second };
  });
  return points;
}

// ---------------------------------------------------------------------------------------------
// Text
// ---------------------------------------------------------------------------------------------

const monthNames = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function readableDate(date) {
  return Number(date.slice(8)) + " " + monthNames[Number(date.slice(5, 7)) - 1] + " " + date.slice(0, 4);
}

function readableNumber(value, decimals) {
  if (value === null || value === undefined) return "no value";
  return value.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}

function readablePrice(value) {
  // Very old prices are far below 1 because of later splits, so they need more decimals.
  return readableNumber(value, value !== null && Math.abs(value) < 1 ? 4 : 2);
}

function readableVolume(value) {
  if (value === null) return "no value";
  // Running totals such as OBV can be negative.
  if (Math.abs(value) >= 1e9) return readableNumber(value / 1e9, 2) + "B";
  if (Math.abs(value) >= 1e6) return readableNumber(value / 1e6, 1) + "M";
  return readableNumber(value, 0);
}

function readablePercentage(value) {
  return (value > 0 ? "+" : "") + readableNumber(value, 1) + "%";
}

function withOpacity(hexColour, opacity) {
  // "#257de0" and 0.5 become "rgba(37,125,224,0.5)".
  const [red, green, blue] = [1, 3, 5].map((start) => parseInt(hexColour.slice(start, start + 2), 16));
  return `rgba(${red},${green},${blue},${opacity})`;
}

function addText(parent, tagName, text, className) {
  const element = document.createElement(tagName);
  element.textContent = text;
  if (className) element.className = className;
  parent.append(element, " ");
  return element;
}

function addColourKey(parent, colour, style) {
  const key = addText(parent, "span", "", "colour-key " + style);
  key.style.background = colour;
  key.style.borderColor = colour;
}

function dateLabels(dates, firstDay, lastDay, chartWidth) {
  // Labels sit on the first available day of each period. The period is the shortest one that
  // leaves enough room (about 80 pixels) between two labels.
  const mostLabels = Math.max(2, Math.floor(chartWidth / 80));
  const month = (date) => Number(date.slice(0, 4)) * 12 + Number(date.slice(5, 7)) - 1;
  const monthLabel = (date) => monthNames[Number(date.slice(5, 7)) - 1] + " " + date.slice(0, 4);
  const yearLabel = (date) => date.slice(0, 4);
  const possiblePeriods = [
    ...[1, 3, 6].map((length) => [(date) => Math.floor(month(date) / length), monthLabel]),
    ...[1, 2, 5, 10, 20].map((length) => [(date) => Math.floor(Number(date.slice(0, 4)) / length), yearLabel]),
  ];
  const numberOfDays = lastDay - firstDay + 1;
  if (numberOfDays <= 60) {
    const step = Math.ceil(numberOfDays / mostLabels);
    const positions = [];
    for (let day = firstDay; day <= lastDay; day += step) positions.push(day);
    return [positions, positions.map((day) => readableDate(dates[day]))];
  }
  for (const [periodOf, label] of possiblePeriods) {
    const positions = [];
    for (let day = Math.max(firstDay, 1); day <= lastDay; day += 1) {
      if (periodOf(dates[day]) !== periodOf(dates[day - 1])) positions.push(day);
    }
    if (positions.length <= mostLabels) return [positions, positions.map((day) => label(dates[day]))];
  }
  return [[firstDay, lastDay], [yearLabel(dates[firstDay]), yearLabel(dates[lastDay])]];
}

// ---------------------------------------------------------------------------------------------
// Drawing
// ---------------------------------------------------------------------------------------------

function arrangePanels() {
  // The panels to show, the height of the whole chart, and the bottom and top of each panel as a
  // share of the plot height. With many panels the chart grows, so the price never gets too small.
  const shownPanels = panels.filter((panel) => !panel.layers || panel.layers.some((layer) => view.layersShown.has(layer)));
  const margins = chartMargins.top + chartMargins.bottom;
  const heightBelowPrice = shownPanels.slice(1).reduce((total, panel) => total + spaceBetweenPanels + panel.height, 0);
  const priceHeight = Math.max(smallestPriceHeight, smallestChartHeight - margins - heightBelowPrice);
  const plotHeight = priceHeight + heightBelowPrice;
  const positions = {};
  let top = plotHeight;
  for (const { name, height = priceHeight } of shownPanels) {
    positions[name] = [Math.max(0, top - height) / plotHeight, top / plotHeight];
    top -= height + spaceBetweenPanels;
  }
  return { shownPanels, positions, chartHeight: plotHeight + margins };
}

function drawChart() {
  const { company, firstDay, lastDay, axisIsLogarithmic, layersShown } = view;
  const { shownPanels, positions, chartHeight } = arrangePanels();
  chartElement.style.height = chartHeight + "px";
  const averageVolumeIsShown = layersShown.has("average_volume");
  const macdIsShown = layersShown.has("macd");
  const adxIsShown = layersShown.has("adx"), ichimokuIsShown = layersShown.has("ichimoku");
  // With Ichimoku, the last available day is followed by the future days of its cloud (decision 68).
  const futureDates = ichimokuIsShown && lastDay === company.dates.length - 1 ? company.ichimoku_cloud.future_dates : [];
  const lastDrawnDay = lastDay + futureDates.length;
  const numberOfDays = lastDay - firstDay + 1;
  const chartWidth = chartElement.clientWidth - chartMargins.left - chartMargins.right;
  // Candles only when each one has enough room; otherwise a line of the close (decision 64).
  const candlesFit = chartWidth / (lastDrawnDay - firstDay + 1) >= settings.minimum_pixels_per_candle;
  view.candlesAreShown = candlesFit;

  const days = Array.from({ length: numberOfDays }, (_, position) => firstDay + position);
  const visible = (columnName) => company.columns[columnName].slice(firstDay, lastDay + 1);
  const line = (columnName, verticalAxis, colour, width, style) => ({
    type: "scatter", mode: "lines", x: days, y: visible(columnName), yaxis: verticalAxis,
    line: { color: colour, width: width, simplify: false, dash: style === "dashed" ? "4px,2px" : "solid" },
    hoverinfo: "none", connectgaps: false,
  });
  // Invisible: a panel reacts to the mouse only if it has at least one line that is not skipped.
  const lineForTheMouse = (columnName, verticalAxis) => line(columnName, verticalAxis, "rgba(0,0,0,0)", 1);
  // The same, at a fixed height, so a panel also reacts where its indicator has no value at all.
  const flatLineForTheMouse = (height, verticalAxis) => ({ ...lineForTheMouse("close", verticalAxis), y: days.map(() => height) });
  const dots = (columnName, verticalAxis, colour) => ({
    type: "scatter", mode: "markers", x: days, y: visible(columnName), yaxis: verticalAxis,
    marker: { color: colour, size: candlesFit ? 4 : 2 }, hoverinfo: "none",
  });
  const bars = (columnName, verticalAxis, colour) => ({
    type: "bar", x: days, y: visible(columnName), yaxis: verticalAxis,
    marker: { color: colour, line: { width: 0 } }, hoverinfo: "none",
  });

  // Vertical ranges, from the visible days and the lines shown only. No value is ever cut (decision 67).
  const withRoom = ([lowest, highest]) => {
    const room = 0.04 * (highest - lowest || Math.abs(highest) || 1);
    return [lowest - room, highest + room];
  };
  const including = (listsOfValues, valuesToInclude) => withRoom(lowestAndHighest([...listsOfValues, valuesToInclude]));
  const withZero = (listsOfValues) => including(listsOfValues, [0]);
  const rangeOfOscillator = ({ lines, fixedRange, mustInclude }) =>
    fixedRange || including(lines.map(({ column }) => visible(column)), mustInclude);

  // The area between two lines, in one colour where the first is above the second and in another
  // where it is below: blue and orange, except for the Ichimoku cloud.
  const areasBetween = (
    firstValues, secondValues, verticalAxis, daysOfValues = days, colourAbove = colours.candle_up, colourBelow = colours.candle_down,
  ) => {
    const points = pointsWithCrossings(daysOfValues, firstValues, secondValues);
    const edge = (values, fillColour) => ({
      type: "scatter", mode: "lines", x: points.x, y: values, yaxis: verticalAxis, hoverinfo: "skip",
      line: { width: 0, simplify: false }, ...(fillColour ? { fill: "tonexty", fillcolor: fillColour } : {}),
    });
    const higher = points.first.map((value, position) => Math.max(value, points.second[position]));
    const lower = points.first.map((value, position) => Math.min(value, points.second[position]));
    return [
      edge(points.second), edge(higher, colourAbove),
      edge(points.second), edge(lower, colourBelow),
    ];
  };
  // The cloud between firstDrawn and lastDrawn: its two areas and its two edges. The part after the
  // last price is lighter.
  const cloudBetween = (firstDrawn, lastDrawn, strength) => {
    const drawnDays = Array.from({ length: lastDrawn - firstDrawn + 1 }, (_, position) => firstDrawn + position);
    const [spanA, spanB] = ["span_a", "span_b"].map((name) => company.ichimoku_cloud[name].slice(firstDrawn, lastDrawn + 1));
    const edge = (values, colour) => ({
      type: "scatter", mode: "lines", x: drawnDays, y: values, yaxis: "y", hoverinfo: "skip",
      line: { color: withOpacity(colour, 2 * strength), width: 1, simplify: false },
    });
    return [
      ...areasBetween(spanA, spanB, "y", drawnDays,
        withOpacity(colours.ichimoku_span_a, strength), withOpacity(colours.ichimoku_span_b, strength)),
      edge(spanA, colours.ichimoku_span_a), edge(spanB, colours.ichimoku_span_b),
    ];
  };
  // The space between the upper and the lower line of a band.
  const spaceInsideBand = ([upper, lower]) => {
    const points = pointsWithCrossings(days, visible(upper.column), visible(lower.column));
    const edge = (values, fill) => ({
      type: "scatter", mode: "lines", x: points.x, y: values, yaxis: "y", hoverinfo: "skip",
      line: { width: 0, simplify: false }, ...fill,
    });
    return [edge(points.second, {}), edge(points.first, { fill: "tonexty", fillcolor: withOpacity(upper.colour, 0.08) })];
  };
  // A band that goes from transparent at a level to its strongest colour at the edge of the panel.
  const gradientBand = (axis, usualLevel, endOfScale, colour) => {
    const transparent = withOpacity(colour, 0), strongest = withOpacity(colour, settings.strongest_opacity_of_background);
    const left = firstDay - 0.5, right = lastDrawnDay + 0.5;
    return {
      type: "scatter", mode: "lines", yaxis: axis, hoverinfo: "skip", line: { width: 0 },
      x: [left, right, right, left], y: [usualLevel, usualLevel, endOfScale, endOfScale], fill: "toself",
      fillgradient: {
        type: "vertical", start: Math.min(usualLevel, endOfScale), stop: Math.max(usualLevel, endOfScale),
        colorscale: endOfScale > usualLevel ? [[0, transparent], [1, strongest]] : [[0, strongest], [1, transparent]],
      },
    };
  };
  const adxLevels = usualLevels.average_directional_index;
  const macdLine = visible("macd_line_12_26_9_percent"), macdSignal = visible("macd_signal_12_26_9_percent");
  const macdDifference = visible("macd_histogram_12_26_9_percent");

  const priceTrace = candlesFit
    ? {
        type: "candlestick", x: days, yaxis: "y", hoverinfo: "skip",
        open: visible("open"), high: visible("high"), low: visible("low"), close: visible("close"),
        increasing: { line: { color: colours.candle_up, width: 1 }, fillcolor: colours.candle_up },
        decreasing: { line: { color: colours.candle_down, width: 1 }, fillcolor: colours.candle_down },
      }
    : line("close", "y", colours.close, 1.5);
  // Support and resistance: from the day of the swing to the last day on screen, dashed if broken.
  const levels = layersShown.has("support_and_resistance") ? levelsOnLastDay().filter(({ price }) => price !== null) : [];
  const levelTraces = levels.map(({ name, price, swingDay, brokenDay }) => ({
    type: "scatter", mode: "lines+text", x: [Math.max(swingDay, firstDay), lastDay], y: [price, price], yaxis: "y", hoverinfo: "skip",
    line: { color: colours.support_and_resistance, width: 1.5, dash: brokenDay === null ? "solid" : "6px,4px" },
    text: [name, ""], textposition: Math.max(swingDay, firstDay) > (firstDay + lastDay) / 2 ? "top left" : "top right",
    textfont: { size: 12, color: "#191919" },
  }));
  const linesOnPrice = [...priceLinesShown(), ...(ichimokuIsShown ? ichimokuLines : [])];
  const traces = [
    // The cloud and the bands come first, so the price is drawn over them.
    ...layersDrawnAsBands.filter((layer) => layersShown.has(layer)).flatMap((layer) => spaceInsideBand(priceLines[layer])),
    ...(ichimokuIsShown ? cloudBetween(firstDay, lastDay, 0.4) : []),
    ...(futureDates.length ? cloudBetween(lastDay, lastDrawnDay, 0.2) : []),
    priceTrace,
    // Candles do not report the day under the mouse correctly, so an invisible line of the close does.
    ...(candlesFit ? [lineForTheMouse("close", "y")] : []),
    ...linesOnPrice.map(({ column, colour, style }) =>
      style === "dots" ? dots(column, "y", colour) : line(column, "y", colour, 1.5, style)),
    ...levelTraces,
    bars("volume", "y2", colours.volume),
    ...(averageVolumeIsShown ? [line("average_volume_20", "y2", colours.average_volume_20, 1.5)] : []),
    ...oscillatorsShown().flatMap(({ axis, levels, lines, ...oscillator }) => {
      const [bottom, top] = rangeOfOscillator({ lines, ...oscillator });
      return [
        gradientBand(axis, levels[1], top, colours.candle_down),
        gradientBand(axis, levels[0], bottom, colours.candle_up),
        ...lines.map(({ column, colour }) => line(column, axis, colour, 1.5)),
        flatLineForTheMouse(bottom, axis),
      ];
    }),
    ...linePanelsShown().flatMap(({ axis, lines, range }) => [
      ...lines.map(({ column, colour }) => line(column, axis, colour, 1.5)),
      // The running totals have a value on every day, and zero is not on their scale.
      ...(range === "visibleValues" ? [] : [flatLineForTheMouse(0, axis)]),
    ]),
    ...(macdIsShown ? [
      ...areasBetween(macdDifference, macdDifference.map(() => 0), "y4"),
      flatLineForTheMouse(0, "y4"), flatLineForTheMouse(0, "y5"),
      ...areasBetween(macdLine, macdSignal, "y5"),
      line("macd_line_12_26_9_percent", "y5", colours.macd_line, 1.5),
      line("macd_signal_12_26_9_percent", "y5", colours.macd_signal, 1.5),
    ] : []),
    ...(adxIsShown ? [
      line("plus_di_14", "y6", colours.candle_up, 1),
      line("minus_di_14", "y6", colours.candle_down, 1),
      line("adx_14", "y6", colours.average_directional_index, 1.75),
      flatLineForTheMouse(0, "y6"),
    ] : []),
  ];

  let [lowestPrice, highestPrice] = lowestAndHighest([
    ...[...(candlesFit ? ["low", "high"] : ["close"]), ...linesOnPrice.map(({ column }) => column)].map(visible),
    ...(ichimokuIsShown ? ["span_a", "span_b"].map((name) => company.ichimoku_cloud[name].slice(firstDay, lastDrawnDay + 1)) : []),
    levels.map(({ price }) => price),
    // A band at or below zero has no place on a logarithmic scale: it is left as a gap (decision 60e).
  ].map((values) => (axisIsLogarithmic ? values.filter((value) => value === null || value > 0) : values)));
  if (axisIsLogarithmic) [lowestPrice, highestPrice] = [Math.log10(lowestPrice), Math.log10(highestPrice)];
  const highestVolume = lowestAndHighest(
    ["volume"].concat(averageVolumeIsShown ? ["average_volume_20"] : []).map(visible)
  )[1];
  const ranges = {
    price: withRoom([lowestPrice, highestPrice]),
    volume: [0, 1.04 * Math.max(highestVolume, 1)],
    difference: withZero([macdDifference]),
    macd: withZero([macdLine, macdSignal]),
  };

  const verticalAxis = (domain, range, extra) => ({
    domain, range, fixedrange: true, zeroline: false, gridcolor: "#efefef", tickfont: { color: "#5f5f5f" }, ...extra,
  });
  // Reference lines: part of the scale = solid, usual levels = dashed (decisions 65 and 84).
  const referenceLine = (axisName, value, isUsualLevel) => ({
    type: "line", xref: "paper", x0: 0, x1: 1, yref: axisName, y0: value, y1: value, layer: "below",
    line: { color: "#8c8c8c", width: 1, dash: isUsualLevel ? "dash" : "solid" },
  });
  const [labelPositions, labelTexts] = dateLabels([...company.dates, ...futureDates], firstDay, lastDrawnDay, chartWidth);

  // The date axis itself writes the dates under the lowest panel; these repeat them under the others.
  const datesUnderPanels = shownPanels.slice(0, -1).flatMap(({ name }) =>
    labelPositions.map((day, position) => ({
      text: labelTexts[position], x: day, xref: "x", xanchor: "center", y: positions[name][0], yref: "paper",
      yanchor: "top", yshift: -6, showarrow: false, font: { size: 12, color: "#5f5f5f" },
    })));

  // Each dividend is a dotted line over the price panel. Only large ones have their amount written
  // on the chart (decision 72).
  const dividends = layersShown.has("dividends") ? dividendsOnScreen() : [];
  const dividendLines = dividends.map(({ day }) => ({
    type: "line", xref: "x", x0: day, x1: day, yref: "y domain", y0: 0, y1: 1, layer: "below",
    line: { color: colours.dividend, width: 1, dash: "dot" },
  }));
  const amountsOfLargeDividends = dividends
    .filter(({ percent }) => percent !== null && percent >= settings.dividend_label_from_percent_of_price)
    .map(({ day, amount, percent }) => ({
      text: "Dividend " + readablePrice(amount) + " (" + readableNumber(percent, 1) + "%)", x: day, xref: "x",
      xanchor: day > (firstDay + lastDay) / 2 ? "right" : "left", y: 1, yref: "y domain", yanchor: "top",
      showarrow: false, font: { size: 12, color: "#191919" }, bgcolor: "rgba(255,255,255,0.8)",
    }));

  // Known data problems: a grey area over the days, or a line on the day of a false price drop.
  const issues = issuesOnScreen();
  const issueMarks = issues.flatMap((issue) => shownPanels.filter(({ name }) => issueIsOnPanel(issue, name)).map(({ axis }) => {
    const place = { xref: "x", yref: axis + " domain", y0: 0, y1: 1, layer: "below" };
    return issue.type === "false_price_drop"
      ? { ...place, type: "line", x0: issue.first_day, x1: issue.first_day, line: { color: colours.data_problem, width: 2 } }
      : {
          ...place, type: "rect", x0: Math.max(issue.first_day, firstDay) - 0.5, x1: Math.min(issue.last_day, lastDay) + 0.5,
          fillcolor: withOpacity(colours.data_problem, opacityOfIssueShading), line: { width: 0 },
        };
  }));
  const namesOfFalseDrops = issues.filter(({ type }) => type === "false_price_drop").map(({ first_day: day }) => ({
    text: "False price drop", x: day, xref: "x", xanchor: day > (firstDay + lastDay) / 2 ? "right" : "left", y: 0, yref: "y domain",
    yanchor: "bottom", showarrow: false, font: { size: 12, color: "#191919" }, bgcolor: "rgba(255,255,255,0.8)",
  }));

  Plotly.react(chartElement, traces, {
    width: chartElement.clientWidth, height: chartHeight,
    margin: { l: chartMargins.left, r: chartMargins.right, t: chartMargins.top, b: chartMargins.bottom },
    paper_bgcolor: "#ffffff", plot_bgcolor: "#ffffff", showlegend: false, bargap: candlesFit ? 0.25 : 0,
    font: { family: 'system-ui, "Segoe UI", Arial, sans-serif', size: 12, color: "#191919" },
    hovermode: "x", hoverdistance: -1, spikedistance: -1, dragmode: "zoom",
    xaxis: {
      range: [firstDay - 0.5, lastDrawnDay + 0.5], anchor: shownPanels[shownPanels.length - 1].axis, rangeslider: { visible: false }, zeroline: false,
      tickvals: labelPositions, ticktext: labelTexts, ticks: "outside", ticklen: 5, tickcolor: "#ffffff", gridcolor: "#efefef", tickfont: { color: "#5f5f5f" },
      showspikes: true, spikemode: "across", spikesnap: "hovered data", spikethickness: 1, spikedash: "solid", spikecolor: "#8c8c8c",
    },
    yaxis: verticalAxis(positions.price, ranges.price, { type: axisIsLogarithmic ? "log" : "linear" }),
    yaxis2: verticalAxis(positions.volume, ranges.volume, { nticks: 4, exponentformat: "B" }),
    ...Object.fromEntries(oscillatorsShown().map((oscillator) => [
      oscillator.axis.replace("y", "yaxis"),
      verticalAxis(positions[oscillator.layer], rangeOfOscillator(oscillator), {
        tickvals: [...oscillator.levels, ...oscillator.middleLine], showgrid: false,
      }),
    ])),
    ...Object.fromEntries(linePanelsShown().map(({ layer, axis, lines, unit, range }) => {
      const values = lines.map(({ column }) => visible(column));
      const verticalRange = {
        aroundZero: () => withZero(values),
        fromZero: () => [0, 1.04 * Math.max(lowestAndHighest(values)[1], 0) || 1],
        visibleValues: () => withRoom(lowestAndHighest(values)),
      }[range]();
      const textOfNumbers = { percent: { ticksuffix: "%" }, shares: { exponentformat: "B" }, number: {} }[unit];
      return [axis.replace("y", "yaxis"), verticalAxis(positions[layer], verticalRange, { nticks: 4, ...textOfNumbers })];
    })),
    ...(macdIsShown ? {
      yaxis4: verticalAxis(positions.difference, ranges.difference, { nticks: 4, ticksuffix: "%" }),
      yaxis5: verticalAxis(positions.macd, ranges.macd, { nticks: 4, ticksuffix: "%" }),
    } : {}),
    ...(adxIsShown ? {
      yaxis6: verticalAxis(positions.adx, [0, 100], { tickvals: [0, ...adxLevels, 50, 75], showgrid: false }),
    } : {}),
    annotations: [...datesUnderPanels, ...amountsOfLargeDividends, ...namesOfFalseDrops],
    shapes: [
      ...issueMarks,
      ...dividendLines,
      ...oscillatorsShown().flatMap(({ axis, levels, middleLine }) => [
        ...middleLine.map((level) => referenceLine(axis, level, false)),
        ...levels.map((level) => referenceLine(axis, level, true)),
      ]),
      ...linePanelsShown().filter(({ range }) => range === "aroundZero").map(({ axis }) => referenceLine(axis, 0, false)),
      ...(macdIsShown ? [referenceLine("y4", 0, false), referenceLine("y5", 0, false)] : []),
      ...(adxIsShown ? adxLevels.map((level) => referenceLine("y6", level, true)) : []),
    ],
  }, { displayModeBar: false, doubleClick: false, showTips: false });

  showPerformance();
  placeLabelsAbovePanels(positions, chartHeight);
  showValuesOfDay(lastDay);
  showDividendNear(null);
  showIssues();
  showLevels();
  hideValueBox();
  showStateOfButtons();
}

function showHeader() {
  // The company and its last day with prices. It does not depend on the dates on screen.
  const { ticker, name, dates, columns, dividends } = view.company;
  const lastDay = dates.length - 1;
  const close = columns.close[lastDay], previousClose = columns.close[lastDay - 1];
  const element = document.getElementById("header");
  element.replaceChildren();
  addText(element, "h1", name + " (" + ticker + ")");
  addText(element, "span", readablePrice(close) + " USD", "last-close");
  const change = close - previousClose;
  const item = addText(element, "span", "");
  addText(item, "span", (change > 0 ? "+" : "") + readableNumber(change, close < 1 ? 4 : 2)
    + " (" + (change > 0 ? "+" : "") + readableNumber(100 * (close / previousClose - 1), 2) + "%)");
  addText(item, "span", "since the previous session, " + readableDate(dates[lastDay - 1]), "secondary");
  const dividend = dividends.days.indexOf(lastDay);
  if (dividend >= 0) {
    addText(element, "span", "Ex-dividend day: the price is lowered by a dividend of " + readablePrice(dividends.amounts[dividend]) + ".", "secondary");
  }
  addText(element, "span", "As of " + readableDate(dates[lastDay]) + " (closing prices), source: " + settings.data_source_name
    + ". Analysis only, not investment advice.", "secondary data-date");
}

function showPerformance() {
  // Total return uses dividend-adjusted prices, price return the quoted ones (decision 57).
  const { company, firstDay, lastDay } = view;
  const element = document.getElementById("performance");
  element.replaceChildren();
  addText(element, "span", "From " + readableDate(company.dates[firstDay]) + " to " + readableDate(company.dates[lastDay]) + ":", "secondary");
  addText(element, "span", "Total return (dividends included)");
  addText(element, "strong", readablePercentage(percentageChange(company.columns.adjusted_close, firstDay, lastDay))).id = "total-return";
  addText(element, "span", "Price return");
  addText(element, "strong", readablePercentage(percentageChange(company.columns.close, firstDay, lastDay))).id = "price-return";
  // A false drop changes the return only if the dates on screen start before it.
  const returnsMayBeWrong = issuesOnScreen().some(({ type, first_day: day }) =>
    type === "unreliable_period" || (type === "false_price_drop" && day > firstDay));
  if (returnsMayBeWrong) addText(element, "strong", "These returns may be wrong: the dates include a known data problem.").id = "returns-warning";
}

function showValuesOfDay(day) {
  // Fills the labels above each panel: the colour, name and value of every line the panel shows.
  const { company, candlesAreShown, axisIsLogarithmic, layersShown } = view;
  const value = (columnName) => company.columns[columnName][day];
  const percentage = (columnName) => readableNumber(value(columnName), 2) + (value(columnName) === null ? "" : "%");

  const fillLabels = (panelName, title, items) => {
    itemsOfLabels[panelName] = items;
    const element = document.getElementById("labels-" + panelName);
    element.replaceChildren();
    addText(element, "strong", title);
    for (const { name, text = "", colour, filled = false, style = "" } of items) {
      const item = addText(element, "span", "");
      if (colour) addColourKey(item, colour, filled ? "filled" : style);
      addText(item, "span", name, "secondary");
      addText(item, "span", text);
    }
  };

  // Bars and candles get a filled key, lines a thin one.
  fillLabels("price", "Price on " + readableDate(company.dates[day]), [
    { name: "Open", text: readablePrice(value("open")) },
    { name: "High", text: readablePrice(value("high")) },
    { name: "Low", text: readablePrice(value("low")) },
    { name: "Close", text: readablePrice(value("close")), colour: candlesAreShown ? undefined : colours.close },
    ...(candlesAreShown ? [
      { name: "closed at or above the open", colour: colours.candle_up, filled: true },
      { name: "closed below it", colour: colours.candle_down, filled: true },
    ] : []),
    { name: axisIsLogarithmic ? "(log scale)" : "(linear scale)" },
  ]);
  // The lines on the price have their own rows, so the price row stays short.
  const distanceText = (distance) => (distance === null ? "" : distance === 0 ? " (equal to the close)"
    : " (close " + readableNumber(Math.abs(distance), 1) + "% " + (distance < 0 ? "below" : "above") + ")");
  const labelsOfLines = (lines) => lines.map(({ column, name, colour, style, distanceColumn }) =>
    ({ name, text: readablePrice(value(column)) + (distanceColumn ? distanceText(value(distanceColumn)) : ""), colour, style }));
  document.getElementById("labels-lines").hidden = priceLinesShown().length === 0;
  fillLabels("lines", "Lines", labelsOfLines(priceLinesShown()));
  document.getElementById("labels-ichimoku").hidden = !layersShown.has("ichimoku");
  const [conversionAndBase, laggingLine] = [ichimokuLines.slice(0, 2), ichimokuLines[2]];
  fillLabels("ichimoku", "Ichimoku", [
    ...labelsOfLines(conversionAndBase),
    { name: "Span A", text: readablePrice(company.ichimoku_cloud.span_a[day]), colour: colours.ichimoku_span_a },
    { name: "Span B", text: readablePrice(company.ichimoku_cloud.span_b[day]), colour: colours.ichimoku_span_b },
    { name: "cloud, A on top", colour: withOpacity(colours.ichimoku_span_a, 0.4), filled: true },
    { name: "cloud, B on top", colour: withOpacity(colours.ichimoku_span_b, 0.4), filled: true },
    { name: "Close drawn 26 days back", colour: laggingLine.colour, style: laggingLine.style },
    { name: "The cloud shows past values drawn 26 days ahead, not a forecast." },
  ]);
  fillLabels("volume", "Volume", [
    { name: "Day", text: readableVolume(value("volume")), colour: colours.volume, filled: true },
    ...(layersShown.has("average_volume") ? [
      { name: "20-day average", text: readableVolume(value("average_volume_20")), colour: colours.average_volume_20 },
    ] : []),
  ]);
  for (const { layer, title, lines } of oscillatorsShown()) {
    fillLabels(layer, title, lines.map(({ column, name, colour, decimals }) =>
      ({ name, text: readableNumber(value(column), decimals), colour })).reverse());
  }
  const textInUnit = {
    percent: percentage,
    shares: (columnName) => readableVolume(value(columnName)),
    number: (columnName) => readableNumber(value(columnName), 2),
  };
  for (const { layer, title, unit, lines } of linePanelsShown()) {
    fillLabels(layer, title, lines.map(({ column, name, colour }) => ({ name, text: textInUnit[unit](column), colour })));
  }
  const macdAreas = [
    { name: "above the signal", colour: colours.candle_up, filled: true },
    { name: "below the signal", colour: colours.candle_down, filled: true },
  ];
  fillLabels("difference", "MACD minus signal (% of the price)", [
    { name: "Difference", text: percentage("macd_histogram_12_26_9_percent") }, ...macdAreas,
  ]);
  fillLabels("macd", "MACD 12, 26, 9 (% of the price)", [
    { name: "MACD", text: percentage("macd_line_12_26_9_percent"), colour: colours.macd_line },
    { name: "Signal", text: percentage("macd_signal_12_26_9_percent"), colour: colours.macd_signal },
    ...macdAreas,
  ]);
  fillLabels("adx", "ADX", [
    { name: "ADX 14", text: readableNumber(value("adx_14"), 1), colour: colours.average_directional_index },
    { name: "+DI", text: readableNumber(value("plus_di_14"), 1), colour: colours.candle_up },
    { name: "-DI", text: readableNumber(value("minus_di_14"), 1), colour: colours.candle_down },
  ]);
}

function showValueBox(day, panelName) {
  // The box next to the mouse: the date, and the values of the panel under the mouse. On the other
  // panels the close comes first, so the price is always there. Call it after showValuesOfDay.
  const element = document.getElementById("value-box");
  const items = panelName === "price"
    ? [
        ...itemsOfLabels.price,
        ...(priceLinesShown().length ? itemsOfLabels.lines : []),
        ...(view.layersShown.has("ichimoku") ? itemsOfLabels.ichimoku : []),
      ]
    : [{ name: "Close", text: readablePrice(view.company.columns.close[day]) }, ...itemsOfLabels[panelName]];
  element.replaceChildren();
  addText(element, "strong", readableDate(view.company.dates[day]));
  for (const { name, text, colour, filled, style = "" } of items) {
    if (!text) continue;  // colour explanations and notes stay above the panel only
    const row = addText(element, "div", "");
    const nameElement = addText(row, "span", "");
    if (colour) addColourKey(nameElement, colour, filled ? "filled" : style);
    addText(nameElement, "span", name, "secondary");
    addText(row, "span", text);
  }
  for (const issue of view.company.known_issues) {
    if (day < issue.first_day || day > issue.last_day || !issueIsOnPanel(issue, panelName)) continue;
    addText(addText(element, "div", "", "issue"), "strong", "Known problem: " + shortNamesOfIssues[issue.type]);
  }
  element.hidden = false;
  view.boxHasValues = true;
}

function showIssues() {
  // The notes about the known data problems of the dates on screen.
  const element = document.getElementById("labels-issues");
  const { dates } = view.company;
  const issues = issuesOnScreen();
  element.hidden = issues.length === 0;
  element.replaceChildren();
  if (issues.length === 0) return;
  addText(element, "strong", issues.length === 1 ? "Known data problem" : "Known data problems");
  for (const { type, first_day: firstDay, last_day: lastDay, note } of issues) {
    const item = addText(element, "span", "");
    const isOneDay = type === "false_price_drop";
    addColourKey(item, isOneDay ? colours.data_problem : withOpacity(colours.data_problem, 2 * opacityOfIssueShading), isOneDay ? "upright" : "filled");
    const period = isOneDay ? readableDate(dates[firstDay])
      : firstDay === 0 ? "Until " + readableDate(dates[lastDay])
      : readableDate(dates[firstDay]) + " to " + readableDate(dates[lastDay]);
    addText(item, "span", period + (type === "unreliable_volume" ? " (volume panels)" : "") + ":");
    addText(item, "span", note, "secondary");
  }
}

function showLevels() {
  // The row about support and resistance. It describes the last day on screen, not the mouse.
  const element = document.getElementById("labels-levels");
  element.hidden = !view.layersShown.has("support_and_resistance");
  if (element.hidden) return;
  const { company, lastDay } = view;
  const close = company.columns.close[lastDay];
  element.replaceChildren();
  addText(element, "strong", "Levels on " + readableDate(company.dates[lastDay]));
  for (const { name, swingType, price, swingDay, brokenDay } of levelsOnLastDay()) {
    const item = addText(element, "span", "");
    if (price === null) {
      addText(item, "span", "No " + name.toLowerCase() + ": no confirmed " + swingType + (swingType === "low" ? " below" : " above") + " the close", "secondary");
      continue;
    }
    addColourKey(item, colours.support_and_resistance, brokenDay === null ? "" : "dashed");
    addText(item, "span", name, "secondary");
    addText(item, "span", readablePrice(price) + " (" + readablePercentage(100 * (price / close - 1)) + " from the close)");
    addText(item, "span", swingType + " of " + readableDate(company.dates[swingDay])
      + (brokenDay === null ? "" : ", broken on " + readableDate(company.dates[brokenDay])), "secondary");
  }
  addText(element, "span", "Most recent levels, not the nearest or the strongest.", "secondary");
}

function hideValueBox() {
  // After this, the box appears again only when the mouse points at a day.
  document.getElementById("value-box").hidden = true;
  view.boxHasValues = false;
}

function placeValueBox(mouseX, mouseY) {
  // Right of the mouse and below it; on the other side where it would leave the window. A box hidden
  // by scrolling comes back here, because Plotly reports a day only once.
  if (!view.boxHasValues) return;
  const element = document.getElementById("value-box");
  element.hidden = false;
  const distance = 16;
  const { width, height } = element.getBoundingClientRect();
  const left = mouseX + distance + width > document.documentElement.clientWidth ? mouseX - distance - width : mouseX + distance;
  const top = mouseY + distance + height > window.innerHeight ? mouseY - distance - height : mouseY + distance;
  element.style.left = Math.max(0, left) + "px";
  element.style.top = Math.max(0, top) + "px";
}

function showDividendNear(day) {
  // The line under the price labels: the dividend closest to the mouse, or how many are on screen.
  // "day" is null when the mouse is not on the chart.
  const element = document.getElementById("labels-dividends");
  element.hidden = !view.layersShown.has("dividends");
  if (element.hidden) return;
  element.replaceChildren();
  const { company, firstDay, lastDay } = view;
  const dividends = dividendsOnScreen();
  if (dividends.length === 0) {
    addText(element, "span", "No dividends in the dates on screen.", "secondary");
    return;
  }
  const key = () => { addText(element, "span", "", "colour-key dotted").style.borderColor = colours.dividend; };
  const chartWidth = chartElement.clientWidth - chartMargins.left - chartMargins.right;
  const daysAround = (pixelsAroundDividend * (lastDay - firstDay + 1)) / chartWidth;
  const distance = (dividend) => Math.abs(dividend.day - day);
  const closest = dividends.reduce((best, dividend) => (distance(dividend) < distance(best) ? dividend : best));
  key();
  if (day === null || distance(closest) > daysAround) {
    addText(element, "span", dividends.length + (dividends.length === 1 ? " dividend" : " dividends")
      + " on screen. Point at a dotted line to see its effect.", "secondary");
    return;
  }

  // The price falls by about the dividend on its date; adding it back shows what the market did.
  const { amount, percent } = closest;
  const close = company.columns.close[closest.day];
  const previousClose = closest.day > 0 ? company.columns.close[closest.day - 1] : null;
  const addItem = (name, text) => {
    const item = addText(element, "span", "");
    addText(item, "span", name, "secondary");
    addText(item, "span", text);
  };
  const change = (value) => (value > 0 ? "+" : "") + readableNumber(value, 2) + "%";
  addText(element, "strong", "Dividend on " + readableDate(company.dates[closest.day]));
  addItem("Amount", readablePrice(amount) + (percent === null ? "" : " (" + readableNumber(percent, 2) + "% of the previous close)"));
  if (previousClose === null) return;
  addItem("Previous close", readablePrice(previousClose));
  addItem("Price change that day", change(100 * (close / previousClose - 1)));
  addItem("Without the dividend effect", change(100 * ((close + amount) / previousClose - 1)));
}

function placeLabelsAbovePanels(positions, chartHeight) {
  // The price labels are above the whole chart; the others sit in the space above their panel.
  // The labels of a hidden panel are hidden with it.
  const plotHeight = chartHeight - chartMargins.top - chartMargins.bottom;
  for (const { name } of panels.slice(1)) {
    const element = document.getElementById("labels-" + name);
    element.hidden = !positions[name];
    if (positions[name]) element.style.top = chartMargins.top + (1 - positions[name][1]) * plotHeight + "px";
  }
}

// ---------------------------------------------------------------------------------------------
// Controls
// ---------------------------------------------------------------------------------------------

function showDays(firstDay, lastDay) {
  // Keeps the view inside the available days and never narrower than a few days.
  const lastAvailableDay = view.company.dates.length - 1;
  lastDay = Math.min(Math.max(lastDay, fewestDaysOnScreen - 1), lastAvailableDay);
  view.firstDay = Math.max(0, Math.min(firstDay, lastDay - fewestDaysOnScreen + 1));
  view.lastDay = lastDay;
  drawChart();
}

function showLastYears(numberOfYears) {
  const dates = view.company.dates;
  showDays(numberOfYears === null ? 0 : firstDayOfLastYears(dates, numberOfYears), dates.length - 1);
}

function moveInTime(direction) {
  // Moves by half of what is on screen and keeps the number of days, stopping at either end.
  const numberOfDays = view.lastDay - view.firstDay + 1;
  const step = direction * Math.ceil(numberOfDays / 2);
  const lastPossibleStart = view.company.dates.length - numberOfDays;
  const firstDay = Math.max(0, Math.min(view.firstDay + step, lastPossibleStart));
  showDays(firstDay, firstDay + numberOfDays - 1);
}

function selectCompany(ticker) {
  // A new company always starts on the opening time frame (decision 62).
  view.company = readCompany(ticker);
  showHeader();
  showLastYears(settings.years_shown_at_opening);
}

function showStateOfButtons() {
  const { company, firstDay, lastDay, axisIsLogarithmic, layersShown } = view;
  const lastAvailableDay = company.dates.length - 1;
  for (const button of document.querySelectorAll("#time-frame-buttons button")) {
    const years = button.dataset.years;
    const startOfButton = years === "all" ? 0 : firstDayOfLastYears(company.dates, Number(years));
    button.setAttribute("aria-pressed", String(lastDay === lastAvailableDay && firstDay === startOfButton));
  }
  for (const button of document.querySelectorAll("#layers button[data-layer]")) {
    const isPressed = button.dataset.layer === "none" ? layersShown.size === 0 : layersShown.has(button.dataset.layer);
    button.setAttribute("aria-pressed", String(isPressed));
  }
  // Each menu shows how many of its indicators are on, so nothing is hidden inside a closed menu.
  for (const menuElement of document.querySelectorAll(".menu")) {
    const checkboxes = [...menuElement.querySelectorAll("input")];
    for (const checkbox of checkboxes) checkbox.checked = layersShown.has(checkbox.dataset.layer);
    const numberOn = checkboxes.filter((checkbox) => checkbox.checked).length;
    const button = menuElement.querySelector("button");
    button.textContent = button.dataset.title + (numberOn ? " (" + numberOn + ")" : "") + " \u25be";
    button.classList.toggle("has-choices", numberOn > 0);
  }
  document.getElementById("earlier-button").disabled = firstDay === 0;
  document.getElementById("later-button").disabled = lastDay === lastAvailableDay;
  document.getElementById("linear-button").setAttribute("aria-pressed", String(!axisIsLogarithmic));
  document.getElementById("logarithmic-button").setAttribute("aria-pressed", String(axisIsLogarithmic));
}

function switchLayer(name) {
  // Turns one layer on or off; "none" turns all of them off.
  if (name === "none") view.layersShown.clear();
  else if (!view.layersShown.delete(name)) view.layersShown.add(name);
  drawChart();
}

function openMenu(menuToOpen) {
  // Only one menu is open at a time; null closes all of them.
  for (const menuElement of document.querySelectorAll(".menu")) {
    const isOpen = menuElement === menuToOpen;
    menuElement.querySelector("button").setAttribute("aria-expanded", String(isOpen));
    menuElement.querySelector(".menu-list").hidden = !isOpen;
  }
}

function createMenu(parent, { title, note, layers }) {
  const menuElement = addText(parent, "div", "", "menu");
  const button = addText(menuElement, "button", title);
  button.type = "button";
  button.dataset.title = title;
  button.disabled = layers.length === 0;
  if (button.disabled) button.title = "No indicators here yet";
  button.addEventListener("click", () => openMenu(button.getAttribute("aria-expanded") === "true" ? null : menuElement));

  const list = addText(menuElement, "div", "", "menu-list");
  if (note) addText(list, "div", note, "menu-note");
  for (const { name, text, explanation } of layers) {
    const item = addText(list, "label", "");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.dataset.layer = name;
    checkbox.addEventListener("change", () => switchLayer(name));
    item.append(checkbox);
    const description = addText(item, "span", "");
    addText(description, "span", text);
    addText(description, "span", explanation, "explanation");
  }
  list.hidden = true;
  button.setAttribute("aria-expanded", "false");
}

function createControls() {
  const selector = document.getElementById("ticker-selector");
  for (const { ticker, name } of settings.companies) selector.add(new Option(name + " (" + ticker + ")", ticker));
  selector.value = settings.opening_ticker;
  selector.addEventListener("change", () => selectCompany(selector.value));

  const buttonGroup = document.getElementById("time-frame-buttons");
  for (const years of [...settings.time_frame_buttons_in_years, null]) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = years === null ? "All" : years + (years === 1 ? " year" : " years");
    button.dataset.years = years === null ? "all" : years;
    button.addEventListener("click", () => showLastYears(years));
    buttonGroup.append(button);
  }
  // "Clean" turns every layer off; the others turn one layer on or off. The dates do not change.
  const layersElement = document.getElementById("layers");
  const addLayerButton = (name, text) => {
    const button = addText(addText(layersElement, "div", ""), "button", text);
    button.type = "button";
    button.dataset.layer = name;
    button.addEventListener("click", () => switchLayer(name));
  };
  addLayerButton("none", "Clean");
  for (const { name, text } of layersWithOwnButton) addLayerButton(name, text);

  const menusElement = addText(layersElement, "div", "");
  menusElement.setAttribute("role", "group");
  menusElement.setAttribute("aria-label", "Indicators");
  addText(menusElement, "span", "Indicators:", "secondary");
  for (const menu of indicatorMenus) createMenu(menusElement, menu);
  // A click outside the menus, or the Escape key, closes the open one.
  document.addEventListener("pointerdown", (event) => { if (!event.target.closest(".menu")) openMenu(null); });
  document.addEventListener("keydown", (event) => {
    const openButton = document.querySelector('.menu > button[aria-expanded="true"]');
    if (event.key !== "Escape" || !openButton) return;
    openMenu(null);
    openButton.focus();
  });
  document.getElementById("earlier-button").addEventListener("click", () => moveInTime(-1));
  document.getElementById("later-button").addEventListener("click", () => moveInTime(1));
  for (const [buttonId, isLogarithmic] of [["linear-button", false], ["logarithmic-button", true]]) {
    document.getElementById(buttonId).addEventListener("click", () => {
      view.axisIsLogarithmic = isLogarithmic;
      drawChart();
    });
  }
}

function listenToTheChart() {
  chartElement.on("plotly_relayout", (change) => {
    // Sent after the user drags across the chart; the new range is in day positions.
    if (change["xaxis.range[0]"] === undefined) return;
    showDays(Math.ceil(change["xaxis.range[0]"]), Math.floor(change["xaxis.range[1]"]));
  });
  chartElement.on("plotly_doubleclick", () => showLastYears(settings.years_shown_at_opening));
  chartElement.on("plotly_hover", (event) => {
    // The day comes from the position of the mouse. The points of the event can belong to another
    // day, for example where an indicator has no value yet. After the last price: the last day.
    const day = Math.max(view.firstDay, Math.min(Math.round(event.xvals[0]), view.lastDay));
    showValuesOfDay(day);
    showDividendNear(day);
    // There are no prices after the last day, so no box there.
    if (event.xvals[0] > view.lastDay + 0.5) return hideValueBox();
    showValueBox(day, panels.find(({ axis }) => axis === event.points[0].yaxis._id).name);
    placeValueBox(event.event.clientX, event.event.clientY);
  });
  // The box follows the mouse inside the same day, and disappears while dragging or scrolling.
  chartElement.addEventListener("mousemove", (event) => placeValueBox(event.clientX, event.clientY));
  chartElement.addEventListener("pointerdown", hideValueBox);
  window.addEventListener("scroll", () => { document.getElementById("value-box").hidden = true; });
  chartElement.on("plotly_unhover", () => {
    showValuesOfDay(view.lastDay);
    showDividendNear(null);
    hideValueBox();
  });
  window.addEventListener("resize", drawChart);
}

createControls();
selectCompany(settings.opening_ticker);
listenToTheChart();
