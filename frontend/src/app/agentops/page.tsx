import { AgentOpsPage } from "./agentops-page";

type SearchParams = Promise<
  Record<string, string | string[] | undefined>
>;

export default async function AgentOpsRoute({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const params = await searchParams;
  const requestedMode = params.mode === "replay" ? "replay" : "remote";
  const scenario =
    typeof params.scenario === "string" ? params.scenario : undefined;

  return <AgentOpsPage requestedMode={requestedMode} scenario={scenario} />;
}
