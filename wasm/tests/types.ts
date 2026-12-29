import { init, parse, parseMany, createParserWorker, type AddressResult } from "cn-address-parser";

await init(new URL("/dist/", location.href));
const records = ["", "朝阳区"] as const;
const single: AddressResult = parse(records[0]);
const batch: AddressResult[] = parseMany(records);
const worker = createParserWorker("/dist/");
const code: string = (await worker.parse(single.detail)).adcode;
const results: AddressResult[] = await worker.parseMany(records);
worker.terminate();
