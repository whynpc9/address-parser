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

/** 加载一次运行时。可指定以 / 结尾的静态资源目录，默认与模块同目录。 */
export function init(baseUrl?: string | URL): Promise<void>;
/** 解析一条收件信息或一份多行表单。调用前须等待 init() 完成。 */
export function parse(text: string): AddressResult;
/** 按输入顺序返回结果，保留空记录。调用前须等待 init() 完成。 */
export function parseMany(records: readonly string[]): AddressResult[];

export interface ParserWorker {
  parse(text: string): Promise<AddressResult>;
  parseMany(records: readonly string[]): Promise<AddressResult[]>;
  /** 释放 Worker，并拒绝所有未完成的请求。 */
  terminate(): void;
}

/** 创建独立的模块 Worker。首次请求自动加载运行时，无需调用 init()。 */
export function createParserWorker(baseUrl?: string | URL): ParserWorker;
