-- Series iniciales. Se podrán ampliar sin cambiar el esquema.
insert into public.serie (codigo, nombre, tipo, proveedor, region, es_objetivo) values
  ('VOO', 'Vanguard S&P 500 ETF', 'etf', 'yfinance', 'EE.UU.', true),
  ('ES=F', 'Futuros E-mini S&P 500', 'futuro', 'yfinance', 'EE.UU.', true),
  ('SPY', 'SPDR S&P 500 ETF Trust', 'etf', 'yfinance', 'EE.UU.', false),
  ('NQ=F', 'Futuros E-mini Nasdaq-100', 'futuro', 'yfinance', 'EE.UU.', false),
  ('^N225', 'Nikkei 225', 'indice', 'yfinance', 'Asia', false),
  ('^HSI', 'Hang Seng Index', 'indice', 'yfinance', 'Asia', false),
  ('^STOXX50E', 'EURO STOXX 50', 'indice', 'yfinance', 'Europa', false),
  ('^GDAXI', 'DAX', 'indice', 'yfinance', 'Europa', false),
  ('^VIX', 'CBOE Volatility Index', 'indice', 'yfinance', 'EE.UU.', false),
  ('DX-Y.NYB', 'Índice dólar estadounidense', 'divisa', 'yfinance', 'Global', false),
  ('CL=F', 'Futuros de petróleo WTI', 'materia_prima', 'yfinance', 'Global', false),
  ('GC=F', 'Futuros de oro', 'materia_prima', 'yfinance', 'Global', false),
  ('DGS2', 'Rendimiento del Tesoro a 2 años', 'bono', 'fred', 'EE.UU.', false),
  ('DGS10', 'Rendimiento del Tesoro a 10 años', 'bono', 'fred', 'EE.UU.', false),
  ('T10Y2Y', 'Diferencial Tesoro 10 años menos 2 años', 'bono', 'fred', 'EE.UU.', false),
  -- FRED solo publica ~3 años de esta serie (licencia de ICE): sirve para la app, no para el backtest largo.
  ('BAMLH0A0HYM2', 'Opción ajustada de spread high yield', 'bono', 'fred', 'EE.UU.', false),
  -- Spread de crédito con historia larga para el backtest: bonos corporativos Baa (Moody's) menos el bono a 10 años.
  ('BAA10Y', 'Spread corporativo Baa vs. bono a 10 años', 'bono', 'fred', 'EE.UU.', false),
  ('WALCL', 'Activos totales de la Reserva Federal', 'macro', 'fred', 'EE.UU.', false)
on conflict (codigo) do nothing;

-- Las URL se verificarán en el issue #7 antes de activar la ingesta.
insert into public.fuente (nombre, tipo, url, activa)
select v.nombre, v.tipo, v.url, v.activa
from (values
  ('Reserva Federal — comunicados', 'rss', 'https://www.federalreserve.gov/feeds/press_all.xml', true),
  ('Departamento del Tesoro — comunicados', 'rss', 'https://home.treasury.gov/feeds/press-releases.xml', true),
  ('CNBC — mercados', 'rss', 'https://www.cnbc.com/id/100003114/device/rss/rss.xml', true),
  ('MarketWatch — principales noticias', 'rss', 'https://feeds.content.dowjones.io/public/rss/mw_topstories', true),
  ('Yahoo Finance — noticias', 'rss', 'https://finance.yahoo.com/news/rssindex', true),
  ('GDELT', 'api', 'https://api.gdeltproject.org/api/v2/doc/doc?format=json', true)
) as v(nombre, tipo, url, activa)
where not exists (select 1 from public.fuente f where f.url = v.url)
on conflict do nothing;
