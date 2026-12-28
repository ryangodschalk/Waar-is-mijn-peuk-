[out:json][timeout:240];
area["ISO3166-1"="NL"][admin_level=2]->.nl;
(
  nwr["shop"~"^(tobacco|newsagent|kiosk|convenience|e-cigarette)$"](area.nl);
  nwr["shop"]["name"~"^(primera|cigo|the read ?shop|bruna|vivant|ako)|tabak|sigar",i](area.nl);
  nwr["amenity"="fuel"](area.nl);
  nwr["railway"="station"](area.nl);
);
out center tags;
