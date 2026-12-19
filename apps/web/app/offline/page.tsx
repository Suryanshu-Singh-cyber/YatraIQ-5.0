import Link from "next/link";
import { SectionCard } from "@/components/Badges";

export default function OfflinePage() {
  return (
    <div className="mx-auto max-w-2xl space-y-4 py-10">
      <SectionCard title="OFFLINE — Cached Journey Shield" subtitle="No network connection detected">
        <p className="text-sm text-mist">
          YatraIQ is showing cached information only. Cached schedules and statuses are not current.
          Live OCR, AI answers, and journey updates need a connection.
        </p>
        <ul className="mt-3 list-decimal space-y-1.5 pl-5 text-xs text-mist">
          <li>Keep your original ticket and ID handy.</li>
          <li>Verify platform/gate and train status at the official station display.</li>
          <li>Use RailMadad or call 139 (Indian Railways) for official assistance.</li>
          <li>Do not cancel the original ticket until a replacement is confirmed.</li>
        </ul>
        <Link href="/" className="mt-4 inline-block rounded-xl bg-glacier px-4 py-2 text-xs font-bold text-navy">
          Reconnect & Retry
        </Link>
      </SectionCard>
    </div>
  );
}
