---
name: A01
description: Uzbek personal assistant with Agent and Dunyo workspaces and a mobile companion.
colors:
  canvas: "#080e20"
  rail: "#0b132a"
  console: "#101a32"
  raised: "#15213b"
  field: "#0c162c"
  line: "#2a3959"
  ink: "#edf3ff"
  muted: "#a6b5cf"
  cyan: "#82d9ff"
  violet: "#9c94eb"
  desktop-action: "#364e98"
  android-action: "#3059bc"
typography:
  desktop-section:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 600
    lineHeight: 1.3
  browser-body:
    fontFamily: "Interface, system-ui, sans-serif"
    fontSize: "15px"
    lineHeight: 1.6
  android-body:
    fontFamily: "system-ui, sans-serif"
    fontSize: "16px"
rounded:
  field: "8px"
  desktop-panel: "14px"
  android-control: "12px"
  android-card: "16px"
  android-hero: "22px"
spacing:
  compact: "8px"
  control: "12px"
  panel: "16px"
components:
  desktop-news:
    typography: "{typography.desktop-section}"
    rounded: "{rounded.desktop-panel}"
    padding: "14px 17px"
  browser-primary:
    backgroundColor: "{colors.cyan}"
    textColor: "#082b26"
    rounded: "{rounded.field}"
    padding: "10px 16px"
  browser-field:
    backgroundColor: "{colors.field}"
    textColor: "{colors.ink}"
    rounded: "{rounded.field}"
    padding: "11px 13px"
  android-primary:
    backgroundColor: "{colors.android-action}"
    textColor: "#e9f2ff"
    rounded: "{rounded.android-control}"
    padding: "{spacing.control}"
  android-tab-active:
    backgroundColor: "#212e57"
    textColor: "#e9f2ff"
    rounded: "{rounded.android-control}"
    padding: "{spacing.control}"
---

# A01

## Overview

A01 opens its desktop workspace on Agent, with Jarvis conversation, device connections and agent configuration. Dunyo opens on the blue-toned world atlas with today's news, public cameras and live TV. Android and iPhone can pair with the desktop browser companion using a QR code.

## Colors

Use navy for the frame, a lighter navy for instruments and near-white for titles. Muted blue distinguishes source names, timestamps and supporting text. Cyan marks focus, links and instrument details. Violet appears in the selected desktop navigation gradient, headline accents and the portrait lighting. Pair service colors with a plain Uzbek status label.

## Typography

Use the locally bundled Geist on desktop. Desktop page titles scale from 25 to 39 px. Browser headings use the local Display font and body text uses Interface. Android uses the system font with a 30 px hero title and 18 px section headings. Keep news sources and times visually secondary to the headlines.

## Layout

- **Desktop.** Agent groups integrations, cameras, subagents, skills and plugins in a toolbar above the Jarvis and chat panels. The panels stack in a narrow window. Dunyo places news above the atlas. Trend Radar compares source counts and opens the corresponding source group. The Xotira graph shows Hindsight's typed links beside the selected node details.
- **Android.** Use one scrolling column up to 640 px wide with an 18 px inset. Follow the portrait and connection state with three labeled destinations in order: Yangiliklar, Suhbat, Xotira. News opens first. Show pairing instructions when the phone needs a connection.
- **Browser.** Keep navigation in a side rail on large screens. At 940 px and narrower it becomes an icon rail. At 700 px and narrower it moves above the workspace as a labeled three-column grid.

## Elevation & Depth

Separate instruments with fine borders and changes in surface tone. The desktop workspace uses a navy radial gradient. The desktop news strip has a muted violet edge. On Android the portrait fades into the left-hand text area, keeping connection feedback legible.

## Shapes

Desktop instruments and the news strip share rounded corners. Give Android’s portrait frame the widest radius, followed by cards and controls. Keep repeated news articles in compact rows. Desktop headlines use a fine leading rule and Android articles use horizontal dividers.

## Components

- **Daily news.** Place publication context beside the title. On Android, show the source and Tashkent-local publication time above each headline. Provide an explicit refresh action and text for an empty feed.
- **Assistant portrait.** Use the observatory and ceramic robot on the desktop Agent page. During live conversation, the 3D face reflects speech and the waveform shows audio output. The floating view keeps the 3D face. Reduced motion keeps its pose static. The Android hero uses the bundled portrait.
- **Navigation and actions.** Mark the current destination programmatically. Desktop primary actions use ice cyan, Android uses blue, and the browser uses cyan. Preserve visible keyboard focus and expose pending or disabled states during requests.
- **Project chat and memory.** Place the project selector above the Android chat prompt. Memory search uses a labeled query field. Wrap long questions, file paths and answers inside their panels.
- **Browser setup and planning.** Advance setup from confirmed account state. Pair calendar entries with the configured timezone and give inbox records a reason for selection. Respect reduced motion in the conversation canvas and control transitions.


## A01 ochiq sayti
Ochiq sayt grafit fonda och rangli matn va yorqin moviy amallar bilan ishlaydi. Sora sarlavhalar, Manrope matn va boshqaruv elementlari uchun mahalliy yuklanadi. Ochilishdagi reaktor foni va oq keramik robot ImageGen’da alohida ishlangan. Windows tugmasi birinchi, macOS DMG yonida. Telefonda reaktor kadrining alohida kesimi yuklanadi, menyu alohida qatorga ko‘chadi va imkoniyatlar mavzu bo‘yicha ochiladi.

Sahifa aylantirilganda reaktor foni va robot turli chuqurlikda siljiydi. Canvas halqalari 3D nuqtalarni perspektivada chizadi va kadrni faqat sahna ko‘rinib turganda yangilaydi. Bo‘limlar ko‘rish maydoniga kirganda ochiladi. Harakatni kamaytirish sozlamasida sahna statik, kontent darhol ko‘rinadi. Interaktiv namuna va imkoniyatlar klaviatura orqali boshqariladi.
