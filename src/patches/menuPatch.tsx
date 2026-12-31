import { FooterLegendProps, afterPatch, findInReactTree, getReactRoot, Navigation } from "decky-frontend-lib";
import { FC, ReactElement, ReactNode, useState } from "react";
import { FaGamepad } from "react-icons/fa";
import { hasMenuItem, isMenuEntry, placePositionedMenuItems } from "./menuOrder";

export const ROMMY_ROUTE = "/rommy-open";
export const DEFAULT_SITE_URL = "http://localhost:8085/";
export const LAST_MENU_POSITION = 99;

interface MainMenuItemPropsBase {
  route: string;
  label: ReactNode;
  onFocus?: () => void;
  onGamepadFocus?: () => void;
  icon?: ReactElement;
  onActivate?: () => void;
}

type MainMenuItemProps = MainMenuItemPropsBase & FooterLegendProps;

interface MenuItemWrapperProps extends MainMenuItemProps {
  MenuItemComponent: FC<MainMenuItemProps>;
  useIconAsProp: boolean;
  getSiteUrl: () => string;
  menuPosition: number;
}

const MenuItemWrapper: FC<MenuItemWrapperProps> = ({ MenuItemComponent, label, useIconAsProp, getSiteUrl, menuPosition: _menuPosition, ...props }) => {
  const [_, setState] = useState(false);
  const icon = <FaGamepad style={{ width: "1em", height: "1em" }} />;
  (props as any)[useIconAsProp ? "icon" : "children"] = icon;

  return (
    <MenuItemComponent
      {...props}
      label={label}
      onActivate={() => {
        const url = getSiteUrl() || DEFAULT_SITE_URL;
        try {
          Navigation.NavigateToExternalWeb(url);
        } catch (e) {
          console.error("[decky-rommy] Failed to open Rommy page", e);
        }
      }}
    />
  );
};

export interface MenuEntryInfo {
  position: number;
  label: string;
  visible: boolean;
}

function findEntriesElementFiber(fiber: any, depth = 0): any {
  for (let f = fiber; f && depth < 12; f = f.sibling) {
    const children = f.memoizedProps?.children;
    if (typeof f.type === "string" && Array.isArray(children) && Array.isArray(children[0])) return f;
    const found = findEntriesElementFiber(f.child, depth + 1);
    if (found) return found;
  }
  return undefined;
}

export function readMenuEntries(): MenuEntryInfo[] | undefined {
  try {
    const tree = getReactRoot(document.getElementById("root") as any);
    const menuNode = findInReactTree(tree, (node: any) => node?.memoizedProps?.navID == "MainNavMenuContainer");
    const fiber = findEntriesElementFiber(menuNode?.child);
    const element = fiber?.stateNode as HTMLElement | undefined;
    if (!element) return undefined;

    const flatten = (nodes: any[]): any[] =>
      nodes.flatMap((e) =>
        Array.isArray(e) ? flatten(e) : typeof e?.key === "string" && e.key.startsWith("menu-plugins-group:") ? flatten(e.props.children) : [e]
      );
    const rendered = flatten(fiber.memoizedProps.children).filter(
      (e) => e?.props?.label && (e.props.onFocus || e.props.onGamepadFocus)
    );
    const items = Array.from(element.querySelectorAll<HTMLElement>("[role=menuitem]"));
    if (items.length !== rendered.length) return undefined;

    const view = element.ownerDocument.defaultView ?? window;
    const entries: MenuEntryInfo[] = [];
    rendered.forEach((e, index) => {
      if (!isMenuEntry(e) || e.key === "romm") return;
      entries.push({
        position: entries.length + 1,
        label: items[index].textContent?.trim() || (typeof e.props.label === "string" ? e.props.label : "?"),
        visible: view.getComputedStyle(items[index]).display !== "none",
      });
    });
    return entries;
  } catch (e) {
    console.log("[decky-rommy] Couldn't read the menu's entries:", e);
    return undefined;
  }
}

export const patchMenu = (getSiteUrl: () => string, getMenuPosition: () => number) => {
  const tree = getReactRoot(document.getElementById("root") as any);
  const menuNode = findInReactTree(tree, (node: any) => node?.memoizedProps?.navID == "MainNavMenuContainer");
  if (!menuNode || !menuNode.return?.type) {
    console.log("[decky-rommy] Failed to find main menu root node.");
    return () => {};
  }

  const orig = menuNode.return.type;
  let patchedInnerMenu: any;
  let unpatched = false;

  const menuWrapper = (props: any) => {
    const ret = orig(props);
    if (unpatched) return ret;
    if (!ret?.props?.children?.props?.children?.[0]?.type) {
      console.log("[decky-rommy] Main menu element not found at expected location");
      return ret;
    }

    if (patchedInnerMenu) {
      ret.props.children.props.children[0].type = patchedInnerMenu;
    } else {
      afterPatch(ret.props.children.props.children[0], "type", (_: any, ret: any) => {
        if (unpatched) return ret;

        const isMenuItemElt = (e: any) =>
          e?.props?.label && (e.props.onFocus || e.props.onGamepadFocus) && e.props.route && e.type?.toString;
        const menuItems = findInReactTree(ret, (node: any) => Array.isArray(node) && node.some(isMenuItemElt)) as Array<any>;

        if (!menuItems) {
          console.log("[decky-rommy] Could not find menu items to patch");
          return ret;
        }

        if (!hasMenuItem(menuItems, "romm")) {
          const menuItem = (menuItems.find((e: any) => isMenuItemElt(e) && isMenuEntry(e)) ||
            menuItems.find((e: any) => isMenuItemElt(e))) as { props: MainMenuItemProps; type: () => ReactElement } | undefined;

          if (!menuItem) {
            console.log("[decky-rommy] Could not find a menu item to copy");
            return ret;
          }

          menuItems.push(
            <MenuItemWrapper
              key={"romm"}
              route={ROMMY_ROUTE}
              label="Rommy"
              menuPosition={getMenuPosition()}
              onFocus={menuItem.props.onFocus}
              onGamepadFocus={menuItem.props.onGamepadFocus}
              useIconAsProp={!!(menuItem.props as any).icon}
              MenuItemComponent={menuItem.type as any}
              getSiteUrl={getSiteUrl}
            />
          );
          console.log("[decky-rommy] Rommy menu item inserted");
        }

        const siblings = findInReactTree(ret, (node: any) => Array.isArray(node) && node.includes(menuItems)) as any[];
        placePositionedMenuItems(menuItems, siblings);

        return ret;
      });
      patchedInnerMenu = ret.props.children.props.children[0].type;
    }
    return ret;
  };

  menuNode.return.type = menuWrapper;
  if (menuNode.return.alternate) {
    menuNode.return.alternate.type = menuNode.return.type;
  }

  return () => {
    unpatched = true;
    if (menuNode.return.type !== menuWrapper) return;
    menuNode.return.type = orig;
    if (menuNode.return.alternate) {
      menuNode.return.alternate.type = menuNode.return.type;
    }
  };
};
