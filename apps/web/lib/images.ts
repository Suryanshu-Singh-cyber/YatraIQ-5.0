const IMAGES: Record<string, string> = {
  "dest-india-jaipur": "/images/jaipur.jpg",
  "dest-india-shimla": "/images/shimla.jpg",
  "dest-switzerland-interlaken": "/images/interlaken.jpg",
  "dest-france-paris": "/images/paris.jpg",
  "dest-japan-kyoto": "/images/kyoto.jpg",
  "dest-italy-venice": "/images/venice.jpg",
  "dest-uae-dubai": "/images/dubai.jpg",
  "dest-singapore": "/images/singapore.jpg",
  "dest-uk-london": "/images/london.jpg",
  "dest-thailand-krabi": "/images/krabi.jpg",
  "dest-australia-sydney": "/images/sydney.jpg",
};

const CITY_ALIASES: Array<[string, string]> = [
  ["jaipur", "/images/jaipur.jpg"],
  ["amber", "/images/jaipur.jpg"],
  ["shimla", "/images/shimla.jpg"],
  ["kufri", "/images/shimla.jpg"],
  ["interlaken", "/images/interlaken.jpg"],
  ["jungfrau", "/images/interlaken.jpg"],
  ["paris", "/images/paris.jpg"],
  ["kyoto", "/images/kyoto.jpg"],
  ["hakone", "/images/kyoto.jpg"],
  ["venice", "/images/venice.jpg"],
  ["dolomites", "/images/venice.jpg"],
  ["dubai", "/images/dubai.jpg"],
  ["singapore", "/images/singapore.jpg"],
  ["london", "/images/london.jpg"],
  ["edinburgh", "/images/london.jpg"],
  ["krabi", "/images/krabi.jpg"],
  ["bangkok", "/images/krabi.jpg"],
  ["sydney", "/images/sydney.jpg"],
  ["blue mountains", "/images/sydney.jpg"],
];

export function destinationImage(idOrName?: string | null): string {
  if (!idOrName) return "/images/hero.jpg";
  if (IMAGES[idOrName]) return IMAGES[idOrName];
  const low = idOrName.toLowerCase();
  const hit = CITY_ALIASES.find(([key]) => low.includes(key));
  return hit ? hit[1] : "/images/hero.jpg";
}
