import { useEffect, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router";

import { ApiError } from "../api/client";
import type { CartLine, FriendView } from "../api/types";
import { LoadingDishes } from "../dishes/DishCard";
import { Menu } from "../dishes/Menu";
import { isOver } from "../orders/live";
import { Road } from "../orders/Road";
import { Bar } from "../together/Bar";
import {
  portionsNow,
  useChoose,
  useFriendMenu,
  useFriendView,
  useInvitation,
  useLeave,
  useSeat,
} from "../together/friend";
import { FriendCard } from "../together/FriendCard";
import { JoinForm } from "../together/JoinForm";
import { MyRules } from "../together/MyRules";
import { Places, SameForMe } from "../together/Places";
import { AskFirst } from "../ui/AskFirst";
import { Button } from "../ui/Button";
import { headline, rupees, stageOf, timeOf } from "../ui/format";
import { SkyScene } from "../sky/SkyScene";
import { Logo } from "../ui/Logo";
import { VegMark } from "../ui/marks";
import { Empty, Loading, Problem } from "../ui/States";
import { useTitle } from "../ui/useTitle";

/** Where the link of a shared cart leads. Nobody needs an account here. */
export function TogetherPage() {
  const { code = "" } = useParams();
  return <Table key={code} code={code} />;
}

function Table({ code }: { code: string }) {
  const [seat, setSeat] = useSeat(code);
  const [wasTakenOff, setTakenOff] = useState(false);
  const sit = (next: string | null) => {
    setSeat(next);
    window.scrollTo(0, 0); // what comes next is another page, although the address stays
  };
  if (seat) {
    return (
      <Seated
        seat={seat}
        onGone={(isTheirWish) => {
          setTakenOff(!isTheirWish);
          sit(null);
        }}
      />
    );
  }
  return <Invited code={code} wasTakenOff={wasTakenOff} onJoined={sit} />;
}

interface FrameProps {
  /** On the dark part. */
  top: ReactNode;
  corner?: ReactNode;
  children?: ReactNode;
}

const Frame = ({ top, corner, children }: FrameProps) => (
  <div className="bg-sky relative flex min-h-dvh flex-col overflow-hidden">
    <SkyScene orb="door" />
    <header className="relative mx-auto flex h-16 w-full max-w-6xl shrink-0 items-center justify-between gap-4 px-4 text-white sm:px-7">
      <Link to="/" className="flex items-center gap-2 font-display text-2xl font-bold">
        <Logo /> Twiggy
      </Link>
      {corner}
    </header>
    <main className="relative flex flex-1 flex-col">
      <div className="mx-auto w-full max-w-6xl px-4 pt-2 pb-5 text-white sm:px-7">{top}</div>
      {children && (
        <div className="flex-1 rounded-t-4xl bg-wash pt-6 pb-36">
          <div className="mx-auto max-w-6xl px-4 sm:px-7">{children}</div>
        </div>
      )}
    </main>
  </div>
);

const Title = ({ children }: { children: ReactNode }) => (
  <h1 className="text-3xl font-bold wrap-anywhere sm:text-4xl">{children}</h1>
);

interface InvitedProps {
  code: string;
  wasTakenOff: boolean;
  onJoined: (seat: string) => void;
}

function Invited({ code, wasTakenOff, onJoined }: InvitedProps) {
  const { data: invitation, error, refetch } = useInvitation(code);
  useTitle(invitation ? `Order with ${invitation.host}` : "Order together");

  if (!invitation) {
    const isWrong = error instanceof ApiError && !error.isTemporary;
    return (
      <Frame top={<Title>Order together</Title>}>
        {isWrong ? (
          <Empty title="This link doesn't work" text={error.message} />
        ) : error ? (
          <Problem error={error} onRetry={refetch} />
        ) : (
          <Loading>
            <div className="loading h-96 max-w-3xl" />
          </Loading>
        )}
      </Frame>
    );
  }

  const { host, restaurant_name: place, state } = invitation;
  return (
    <Frame
      top={
        <>
          <Title>
            {host} is ordering from {place}
          </Title>
          {state === "open" && (
            <p className="mt-1 text-lg text-leaf-200">
              Choose what you want. It lands in the same order, and {host} places it for everyone.
            </p>
          )}
        </>
      }
    >
      {state === "open" ? (
        <div className="max-w-3xl">
          {wasTakenOff && (
            <p role="status" className="mb-6 rounded-2xl bg-warm px-5 py-3">
              You are not on the list any more. If that was a mistake, just join again.
            </p>
          )}
          <JoinForm code={code} host={host} onJoined={onJoined} />
        </div>
      ) : (
        <Empty
          title={state === "ordered" ? `${host} has ordered already` : "The link is closed"}
          text={
            state === "ordered"
              ? "This link was for that order. For the next one there will be a new link."
              : `Ask ${host} to open it again, and then look here once more.`
          }
        >
          {state === "closed" && (
            <Button look="main" onClick={() => refetch()}>
              Look again
            </Button>
          )}
        </Empty>
      )}
    </Frame>
  );
}

interface SeatedProps {
  seat: string;
  onGone: (isTheirWish: boolean) => void;
}

function Seated({ seat, onGone }: SeatedProps) {
  const { data: view, error, refetch } = useFriendView(seat);
  const choose = useChoose(seat);
  const menu = useFriendMenu(seat, view);
  const isGone = error instanceof ApiError && error.code === "NOT_JOINED";
  useEffect(() => {
    if (isGone) onGone(false);
  }, [isGone, onGone]);
  useTitle(
    view?.order ? headline(view.order) : view ? `Order with ${view.host}` : "Order together",
  );

  if (!view) {
    return (
      <Frame top={<Title>Order together</Title>}>
        {error && !isGone ? (
          <Problem error={error} onRetry={refetch} />
        ) : (
          <Loading>
            <LoadingDishes />
          </Loading>
        )}
      </Frame>
    );
  }

  const isOpen = view.state === "open";
  const menuNow = isOpen ? menu.data : undefined;
  const possible = new Set(menuNow?.flatMap((dish) => (dish.blocked ? [] : dish.dish_id)));
  const take = ({ dish_id }: CartLine) =>
    choose({ dish_id, quantity: portionsNow(seat, dish_id) + 1 });
  return (
    <Frame
      corner={isOpen && <MyRules seat={seat} view={view} />}
      top={
        <>
          <Heading view={view} />
          <Places
            people={view.people}
            isOpen={isOpen}
            renderDishAction={(dish) =>
              possible.has(dish.dish_id) && <SameForMe dish={dish} onTake={() => take(dish)} />
            }
          />
        </>
      }
    >
      {isOpen ? (
        <>
          {menu.data ? (
            <Menu
              dishes={menu.data}
              cuisine={view.cuisine}
              nothing={`Nothing on this menu fits both your food and ${view.host}'s order.`}
              renderCard={(dish) => <FriendCard key={dish.dish_id} dish={dish} seat={seat} />}
            />
          ) : menu.error ? (
            <Problem error={menu.error} onRetry={menu.refetch} />
          ) : (
            <Loading>
              <LoadingDishes />
            </Loading>
          )}
          <Leave seat={seat} view={view} onLeft={() => onGone(true)} />
          <Bar seat={seat} view={view} />
        </>
      ) : (
        <MyPart view={view} />
      )}
    </Frame>
  );
}

function Heading({ view }: { view: FriendView }) {
  const { host, restaurant_name: place, order, people } = view;
  if (order) {
    return (
      <div className="mb-8 max-w-2xl">
        <p className="text-leaf-200">
          {host} has ordered from {place}.
        </p>
        <Title>{headline(order)}</Title>
        <p role="status" className="mt-1 mb-5 text-lg">
          {stageOf(order, host)}
        </p>
        {order.status !== "CANCELLED" && <Road order={order} />}
      </div>
    );
  }
  return (
    <div className="mb-4">
      <Title>Eating with {host}</Title>
      <p className="mt-1 flex flex-wrap gap-x-4 text-leaf-200">
        <span>
          {place}, {view.cuisine}
        </span>
        {view.state === "open" && <span>Open until {timeOf(view.open_until)}</span>}
        {people.length > 0 && <span>{rupees(view.total)} in all</span>}
      </p>
      {view.state === "closed" && (
        <p role="status" className="mt-4 w-fit rounded-2xl bg-warm px-5 py-3 text-ink">
          The link is closed. {host} can open it again if something is missing.
        </p>
      )}
    </div>
  );
}

/** What someone takes, for when nothing can be changed any more. */
function MyPart({ view }: { view: FriendView }) {
  const me = view.people.find((one) => one.is_you);
  return (
    <div className="max-w-xl">
      <section className="rounded-3xl bg-surface p-6 shadow-card">
        <h2 className="text-xl font-bold">Your part</h2>
        {me?.dishes.length ? (
          <>
            <ul className="mt-3 space-y-1.5">
              {me.dishes.map((dish) => (
                <li key={dish.dish_id} className="flex items-start gap-2">
                  <VegMark type={dish.veg_type} className="mt-1 size-3.5" />
                  <span className="flex-1 leading-snug">
                    {dish.quantity} x {dish.name}
                  </span>
                  <span className="tabular-nums">{rupees(dish.line_total)}</span>
                </li>
              ))}
            </ul>
            <p className="mt-3 flex items-baseline justify-between border-t border-dashed border-leaf-300 pt-3">
              <span>Of {rupees(view.total)} in all</span>
              <strong className="font-display text-xl tabular-nums">{rupees(me.total)}</strong>
            </p>
          </>
        ) : (
          <p className="mt-2 text-muted">Nothing in this order is for you.</p>
        )}
      </section>
      {view.order && (
        <p className="mt-4 text-center text-sm text-muted">
          {!isOver(view.order) &&
            "This page follows the order by itself. Twiggy is a demo, so its clock runs faster. "}
          <Link to="/" className="font-semibold text-brand underline">
            Order something yourself
          </Link>
        </p>
      )}
    </div>
  );
}

interface LeaveProps {
  seat: string;
  view: FriendView;
  onLeft: () => void;
}

function Leave({ seat, view, onLeft }: LeaveProps) {
  const leave = useLeave(seat);
  return (
    <div className="mt-12 flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-muted">
      <p>Not eating with them after all?</p>
      <AskFirst
        name="Leave this order"
        look="line"
        title="Leave this order?"
        text={`What you have chosen will leave ${view.host}'s cart, too.`}
        yes="Yes, leave"
        no="Stay"
        action={{ ...leave, mutate: () => leave.mutate(undefined, { onSuccess: onLeft }) }}
      />
    </div>
  );
}
