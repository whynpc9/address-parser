import {
  init, parse, parseMany, getRegionCodes, createParserWorker, type AddressResult, type RegionCodes,
} from "cn-address-parser";

await init(new URL("/dist/", location.href));
const records = ["", "朝阳区"] as const;
const single: AddressResult = parse(records[0]);
const batch: AddressResult[] = parseMany(records);
const codes: RegionCodes = getRegionCodes(single);
const county: string = getRegionCodes({ province: "海南省", district: "通什市" }, 1988).district_code;
const worker = createParserWorker("/dist/");
const code: string = (await worker.parse(single.detail)).adcode;
const results: AddressResult[] = await worker.parseMany(records);
const former: RegionCodes = await worker.getRegionCodes(single, 2019);
worker.terminate();
