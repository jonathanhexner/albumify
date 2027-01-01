import { redirect } from "next/navigation";

// W2 brings the landing page; until then the home is the albums list.
export default function Home() {
  redirect("/albums");
}
