import { SiteHeader } from "@/components/site-header";

export default function ReviewerLayout({ children }: LayoutProps<"/reviewer">) {
  return (
    <>
      <SiteHeader
        title="심사 담당자"
        links={[{ href: "/reviewer/packages", label: "패키지 검토" }]}
      />
      <main className="page">{children}</main>
    </>
  );
}
