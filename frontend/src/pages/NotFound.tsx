import { Compass } from 'lucide-react';
import { Card } from '@/components/common/Card';
import { LinkButton } from '@/components/common/Button';
import { EmptyState } from '@/components/common/Feedback';

export default function NotFound() {
  return <Card><EmptyState icon={<Compass className="h-6 w-6" />} title="Page not found" description="That address doesn't match any page in LiveRAG." action={<LinkButton to="/" variant="primary">Go to dashboard</LinkButton>} /></Card>;
}
