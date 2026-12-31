import Link from "next/link";

import { ConnectionStatus } from "@/features/system/connection-status";

export default function HomePage() {
  return (
    <main className="page">
      <h1>EduSTO</h1>
      <ul>
        <li>
          <Link href="/company/upload">기업 담당자</Link>
        </li>
        <li>
          <Link href="/reviewer/packages">심사 담당자</Link>
        </li>
      </ul>
      <ConnectionStatus />
    </main>
  );
}
