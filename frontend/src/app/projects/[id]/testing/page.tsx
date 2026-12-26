import ProjectDrafts from "../../../project-drafts";

export default async function ProjectTestingPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ProjectDrafts mode="detail" selectedProjectId={id} projectSection="testing" />;
}
