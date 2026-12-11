import type { Dish, Menu } from "@/lib/types";
import { Card, Tile } from "../ui/Card";
import { Pill } from "../ui/Pill";

function DishTile({ dish }: { dish: Dish }) {
  return (
    <Tile className="px-3 py-3">
      <p lang="hi" className="font-hindi text-[17px] font-semibold leading-tight text-ink">{dish.name_hi}</p>
      <p className="mt-0.5 text-sm text-ink-2">{dish.name_en}</p>
    </Tile>
  );
}

export function MenuCard({ menu }: { menu: Menu | null }) {
  return (
    <Card title="आज का खाना" hindiTitle aside="Today’s menu">
      {menu ? (
        <>
          <div className="grid grid-cols-3 gap-2">
            <DishTile dish={menu.main} />
            <DishTile dish={menu.side} />
            <DishTile dish={menu.staple} />
          </div>
          {menu.why.length > 0 && (
            <ul className="mt-3 flex flex-wrap gap-2">
              {menu.why.map((reason) => (
                <li key={reason}><Pill lang="hi" className="font-hindi">{reason}</Pill></li>
              ))}
            </ul>
          )}
        </>
      ) : (
        <p className="text-ink-2">The cook hasn’t picked a menu yet. Run the morning agent to plan one.</p>
      )}
    </Card>
  );
}
