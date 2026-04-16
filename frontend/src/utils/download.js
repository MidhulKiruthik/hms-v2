export function resolveFilenameFromDisposition(contentDisposition, fallbackName) {
  if (!contentDisposition) return fallbackName

  const utfMatch = contentDisposition.match(/filename\*=UTF-8''([^;]+)/i)
  if (utfMatch?.[1]) {
    try {
      return decodeURIComponent(utfMatch[1])
    } catch {
      return utfMatch[1]
    }
  }

  const quotedMatch = contentDisposition.match(/filename="([^"]+)"/i)
  if (quotedMatch?.[1]) return quotedMatch[1]

  const plainMatch = contentDisposition.match(/filename=([^;]+)/i)
  if (plainMatch?.[1]) return plainMatch[1].trim()

  return fallbackName
}

export function triggerBrowserDownload(blob, filename) {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
}

export async function parseBlobError(error) {
  const resp = error?.response
  if (!resp?.data || !(resp.data instanceof Blob)) {
    return error?.response?.data?.error || error?.message || 'Request failed'
  }

  try {
    const text = await resp.data.text()
    const parsed = JSON.parse(text)
    return parsed?.error || text || 'Request failed'
  } catch {
    return 'Request failed'
  }
}
