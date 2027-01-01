/** 缺失字段为空字符串，号码和代码保留前导零。 */
export interface AddressResult {
  province: string;
  city: string;
  district: string;
  detail: string;
  name: string;
  mobile: string;
  landline: string;
  postcode: string;
  adcode: string;
}

/** 指定年末的六位行政区划代码，未匹配的层级为空字符串。 */
export interface RegionCodes {
  province_code: string;
  city_code: string;
  district_code: string;
}

/** 加载一次运行时。可指定以 / 结尾的静态资源目录，默认与模块同目录。 */
export function init(baseUrl?: string | URL): Promise<void>;
/** 解析一条收件信息或一份多行表单。调用前须等待 init() 完成。 */
export function parse(text: string): AddressResult;
/** 按输入顺序返回结果，保留空记录。调用前须等待 init() 完成。 */
export function parseMany(records: readonly string[]): AddressResult[];
/** 按省、市、区县全名查表。年份范围为 1981–2025，默认为 2025。调用前须等待 init() 完成。 */
export function getRegionCodes(result: Partial<AddressResult>, year?: number): RegionCodes;

export interface ParserWorker {
  parse(text: string): Promise<AddressResult>;
  parseMany(records: readonly string[]): Promise<AddressResult[]>;
  getRegionCodes(result: Partial<AddressResult>, year?: number): Promise<RegionCodes>;
  /** 释放 Worker，并拒绝所有未完成的请求。 */
  terminate(): void;
}

/** 创建独立的模块 Worker。首次请求自动加载运行时，无需调用 init()。 */
export function createParserWorker(baseUrl?: string | URL): ParserWorker;
