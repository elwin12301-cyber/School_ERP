/** Line icons for the menu and the home page. Decoration only: the words beside them say what they are. */
const PATHS = {
  home: "M3 11l9-7 9 7M5 10v10h14V10M10 20v-6h4v6",
  person: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 20c0-4 4-6 8-6s8 2 8 6",
  people: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2 20c0-4 3-6 7-6s7 2 7 6M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14c2.500.8 4 2.900 4 6",
  bell: "M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4",
  chat: "M4 5h16v11H9l-5 4z",
  rupee: "M7 4h11M7 9h11M7 4c8 0 8 10 0 10l8 6",
  bus: "M5 4h14v13H5zM5 11h14M8 17v3M16 17v3M8.500 14h.1M15.500 14h.1",
  book: "M12 6c-2-2-5-2-9-1v14c4-1 7-1 9 1 2-2 5-2 9-1V5c-4-1-7-1-9 1zM12 6v14",
  check: "M4 5h16v15H4zM4 9h16M8 3v4M16 3v4M8.500 14.500l2.500 2.500 4.500-4.500",
  exam: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h5",
  school: "M3 20h18M5 20V9l7-5 7 5v11M10 20v-5h4v5M12 9.500v.1",
  shield: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z",
  list: "M9 6h11M9 12h11M9 18h11M4 6h.1M4 12h.1M4 18h.1",
} as const;

export type IconName = keyof typeof PATHS;

/** The icon of a page, from the first part of its address. */
const FOR: Record<string, IconName> = {
  "": "home", customers: "school", "platform-activity": "list", applications: "exam", "applicant-fees": "rupee",
  "staff-records": "people", students: "people", attendance: "check", exams: "exam", fees: "rupee", academics: "book",
  staff: "person", roles: "shield", schools: "school", organization: "school", activity: "list", "my-record": "person",
  notices: "bell", news: "bell", circulars: "bell", messages: "chat", payroll: "rupee", transport: "bus",
  library: "book", "my-library": "book", family: "person",
};

export const iconFor = (path: string): IconName => FOR[path.split("/")[1] ?? ""] ?? "list";

export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={PATHS[name]} />
    </svg>
  );
}
