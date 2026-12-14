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

-- Fuentes verificadas para la ingesta de noticias del issue #7.
insert into public.fuente (nombre, tipo, url, activa)
select v.nombre, v.tipo, v.url, v.activa
from (values
  ('Reserva Federal — comunicados', 'rss', 'https://www.federalreserve.gov/feeds/press_all.xml', true),
  -- El Tesoro no publica un RSS de comunicados.
  ('Departamento del Tesoro — comunicados', 'rss', 'https://home.treasury.gov/feeds/press-releases.xml', false),
  ('CNBC — mercados', 'rss', 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114', true),
  ('MarketWatch — principales noticias', 'rss', 'https://feeds.content.dowjones.io/public/rss/mw_topstories', true),
  ('Yahoo Finance — noticias', 'rss', 'https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC&region=US&lang=en-US', true),
  ('Casa Blanca — noticias', 'rss', 'https://www.whitehouse.gov/news/feed/', true),
  -- GDELT aplica un límite de una petición cada cinco segundos y devuelve 429 aun respetándolo.
  ('GDELT', 'api', 'https://api.gdeltproject.org/api/v2/doc/doc?format=json', false)
) as v(nombre, tipo, url, activa)
where not exists (select 1 from public.fuente f where f.nombre = v.nombre)
on conflict do nothing;

-- También corrige instalaciones anteriores del seed, que identificaban las fuentes por URL.
update public.fuente as f
set url = v.url,
    activa = v.activa,
    tipo = v.tipo
from (values
  ('Reserva Federal — comunicados', 'rss', 'https://www.federalreserve.gov/feeds/press_all.xml', true),
  ('Departamento del Tesoro — comunicados', 'rss', 'https://home.treasury.gov/feeds/press-releases.xml', false),
  ('CNBC — mercados', 'rss', 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114', true),
  ('MarketWatch — principales noticias', 'rss', 'https://feeds.content.dowjones.io/public/rss/mw_topstories', true),
  ('Yahoo Finance — noticias', 'rss', 'https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC&region=US&lang=en-US', true),
  ('Casa Blanca — noticias', 'rss', 'https://www.whitehouse.gov/news/feed/', true),
  ('GDELT', 'api', 'https://api.gdeltproject.org/api/v2/doc/doc?format=json', false)
) as v(nombre, tipo, url, activa)
where f.nombre = v.nombre;
