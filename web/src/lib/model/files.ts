// Files a person hands the app: which are books, what format each is, how
// one is read into the data: URL calibre's JSON endpoints take, and where a
// book's upload has got to.
import type { AddResult } from '@/lib/edit'

// calibre's BOOK_EXTENSIONS (src/calibre/ebooks/__init__.py). A file dropped
// on the library is taken as a book only with one of these.
const BOOK_EXTENSIONS = new Set(
  (
    'lrf rar zip rtf lit txt txtz text htm xhtm html htmlz xhtml pdf pdb ' +
    'updb pdr prc mobi azw doc epub fb2 fbz djv djvu lrx cbr cb7 cbz cbc ' +
    'oebzip rb imp odt chm tpz azw1 pml pmlz mbp tan snb xps oxps azw4 ' +
    'book zbf pobi docx docm md textile markdown ibook ibooks iba azw3 ps ' +
    'kepub kfx kpf'
  ).split(' '),
)

/** A file's format as calibre names it, from its extension: EPUB. '' for none. */
export function extension(f: File): string {
  return f.name.includes('.') ? f.name.split('.').pop()!.toUpperCase() : ''
}

/** Whether this is an ACSM: a ticket from a shop or library for a book. */
function isAcsm(f: File): boolean {
  return extension(f) === 'ACSM'
}

/**
 * Whether to take this file as a book: one calibre reads, or an ACSM, which
 * a calibre plugin turns into its book.
 */
export function isBook(f: File): boolean {
  return BOOK_EXTENSIONS.has(extension(f).toLowerCase()) || isAcsm(f)
}

const ADEPT = 'http://ns.adobe.com/adept'
/** An ACSM is a few KB. Anything much larger is not read to find out. */
const ACSM_MAX_SIZE = 64 * 1024

/**
 * Whether this is an ACSM that is too old to be exchanged for its book. That
 * is the ticket's own expiry, not the date a loan ends, which is further
 * inside. False when the file does not clearly say.
 */
export async function isExpiredAcsm(f: File): Promise<boolean> {
  if (!isAcsm(f) || f.size > ACSM_MAX_SIZE) return false
  const token = new DOMParser().parseFromString(
    await f.text(),
    'application/xml',
  ).documentElement
  if (token.namespaceURI !== ADEPT || token.localName !== 'fulfillmentToken')
    return false

  const expires = Array.from(token.children)
    .find((el) => el.namespaceURI === ADEPT && el.localName === 'expiration')
    ?.textContent?.trim()
  // An explicit offset keeps the check independent of the browser's time zone.
  if (!expires || !/(?:Z|[+-]\d{2}:\d{2})$/.test(expires)) return false
  return Date.parse(expires) <= Date.now()
}

/** Where calibre keeps a book's data files, beside its books. */
const DATA_DIR = 'data/'

/** A data file's name, from its path in the book's folder. */
export function dataFileName(relpath: string): string {
  return relpath.startsWith(DATA_DIR) ? relpath.slice(DATA_DIR.length) : relpath
}

/** The path a data file of this name has in the book's folder. */
export function dataFilePath(name: string): string {
  return DATA_DIR + name
}

/** A file as a data: URL, for the endpoints that take JSON. */
export function readAsDataUrl(file: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader()
    r.onload = () => resolve(r.result as string)
    r.onerror = () => reject(r.error)
    r.readAsDataURL(file)
  })
}

/**
 * A picture as set-fields takes a cover: a data: URL of a JPEG or PNG, which
 * is all calibre accepts there. Anything else the browser can show is drawn
 * once and sent as a JPEG.
 */
export async function coverDataUrl(file: Blob): Promise<string> {
  if (file.type === 'image/jpeg' || file.type === 'image/png') {
    return readAsDataUrl(file)
  }
  const bitmap = await createImageBitmap(file)
  const canvas = document.createElement('canvas')
  canvas.width = bitmap.width
  canvas.height = bitmap.height
  canvas.getContext('2d')!.drawImage(bitmap, 0, 0)
  bitmap.close()
  return canvas.toDataURL('image/jpeg', 0.92)
}

/** A book file given to Add books, and where its upload is. */
export interface Upload {
  key: number
  file: File
  /** Add it even when calibre thinks the book is there already. */
  duplicates: boolean
  state: 'waiting' | 'sending' | 'added' | 'duplicate' | 'failed'
  progress: number
  result?: AddResult
  error?: string
}
