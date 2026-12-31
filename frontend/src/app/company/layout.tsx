import { SiteHeader } from "@/components/site-header";

export default function CompanyLayout({ children }: LayoutProps<"/company">) {
  return (
    <>
      <SiteHeader
        title="기업 담당자"
        links={[
          { href: "/company/upload", label: "기록 업로드" },
          { href: "/company/diagnosis", label: "무료 진단 결과" },
          { href: "/company/package", label: "수익권 조건·패키지" },
        ]}
      />
      <main className="page">{children}</main>
    </>
  );
}
