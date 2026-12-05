const taipeiParts = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Taipei", year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
})

function dateParts(value: Date) {
  return Object.fromEntries(taipeiParts.formatToParts(value).map(({ type, value }) => [type, value]))
}

export function taipeiInput(value: string): string {
  const { year, month, day, hour, minute } = dateParts(new Date(value))
  return `${year}-${month}-${day}T${hour}:${minute}`
}

export function taipeiToday(): string {
  const { year, month, day } = dateParts(new Date())
  return `${year}-${month}-${day}`
}

export function dateLabel(iso: string): string {
  return iso.replaceAll("-", "/")
}

export function dateRange(start: string, end: string): string {
  return start === end ? dateLabel(start) : `${dateLabel(start)} 至 ${dateLabel(end)}`
}

export function timestampLabel(iso: string): string {
  return taipeiInput(iso).replace("T", " ").replaceAll("-", "/")
}

export function timeLabel(value: string): string {
  return value.slice(0, 5)
}
