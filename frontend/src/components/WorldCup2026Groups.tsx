import {
  getWorldCupGroupsWidget,
  getWorldCupPlayoffWidget,
} from '@/lib/tournamentWidgets';
import WorldCup2026GroupsClient from '@/components/WorldCup2026GroupsClient';

export default async function WorldCup2026Groups() {
  const [groupsData, playoffData] = await Promise.all([
    getWorldCupGroupsWidget(),
    getWorldCupPlayoffWidget(),
  ]);

  if (!groupsData) {
    return null;
  }

  return (
    <WorldCup2026GroupsClient
      groupsData={groupsData}
      playoffData={playoffData}
    />
  );
}
