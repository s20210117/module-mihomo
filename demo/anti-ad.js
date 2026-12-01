const main = (config) => {
  const name = "anti-ad";

  config["rule-providers"] = config["rule-providers"] || {};
  config["rule-providers"][name] = {
    type: "http",
    behavior: "domain",
    format: "mrs",
    url: "https://anti-ad.net/mihomo.mrs",
    path: "./ruleset/anti-ad.mrs",
    interval: 0
  };

  const rule = `RULE-SET,${name},REJECT`;
  config.rules = [
    rule,
    ...(config.rules || []).filter((item) => item !== rule)
  ];

  return config;
};
